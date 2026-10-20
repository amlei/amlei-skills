/**
 * 豆包（doubao.com）图像生成适配器。
 *
 * 会话模型：一次任务里的所有出图都发生在同一个对话里——
 * 进入 chat 页后不再新建对话，逐条发送提示词，靠「已见生成图 ID 基线」识别每次的新图。
 *
 * DOM 要点（2026-09 实测，DOM 变了先改这里）：
 * - 登录态：侧栏有文案为「用户*」的 button；未登录会出现登录引导。
 * - 图像生成入口：button「图像生成」；激活后输入框上方出现「图像生成 ×」chip，且在同一对话内持续生效。
 * - 模型：button「模型」→ 菜单项 Seedream 5.0 Flash（专业快速，免费最高档）/ 5.0 Pro（升级·4 倍消耗）/ 4.5 / 4.0。
 * - 比例：button「比例」→ 自动/9:16/2:3/3:4/1:1/4:3/3:2/16:9（无 2.35:1）。
 *   选择后必须按 Escape 关闭菜单，否则浮层会挡住输入框的点击。
 * - 输入框：div.tiptap.ProseMirror[contenteditable=true]，用 keyboard.insert_text 写入（保换行），Enter 发送。
 * - 结果图：只认最后一个 `[data-testid="message_image_content"]` 容器。
 *   正文里的 `[data-testid="mdbox_image"]` 和侧栏缩略图不是下载结果。
 *   同一张图先以缩略图加载，再换成 2048px 左右原图；按 `/rc_gen_image/<id>`
 *   归并尺寸变体，只下载最高分辨率版本。
 * - 忙碌判定：检查最后一个结果容器所在消息块内的状态文案。
 */
import fs from "node:fs";
import path from "node:path";
import type { BrowserContext, Page } from "playwright-core";
import {
  generatedImageKey,
  pickBestResultImages,
  type ImageCandidate,
} from "./image-selection.js";
import type { GenJob, GenResult, Platform } from "./types.js";

const CHAT_URL = "https://www.doubao.com/chat/";
const FREE_MODEL = "Seedream 5.0 Flash";
const RESULT_IMAGE_CONTENT = '[data-testid="message_image_content"]';
const HIGH_RES_MIN_WIDTH = 1500;

function stripFrontmatter(text: string): string {
  if (text.startsWith("---")) {
    const end = text.indexOf("\n---", 3);
    if (end > 0) return text.slice(text.indexOf("\n", end + 1)).trim();
  }
  return text.trim();
}

async function latestResultImages(page: Page): Promise<ImageCandidate[]> {
  return page.evaluate((selector) => {
    const containers = document.querySelectorAll(selector);
    const container = containers.item(containers.length - 1);
    if (!container) return [];

    const out: Array<{ src: string; w: number; h: number; order: number }> = [];
    container.querySelectorAll("img").forEach((im, order) => {
      const src = (im as HTMLImageElement).currentSrc || im.getAttribute("src") || "";
      if (!src.startsWith("http")) return;
      if ((im as HTMLImageElement).naturalWidth >= 200)
        out.push({
          src,
          w: (im as HTMLImageElement).naturalWidth,
          h: (im as HTMLImageElement).naturalHeight,
          order,
        });
    });
    return out;
  }, RESULT_IMAGE_CONTENT);
}

async function isBusy(page: Page): Promise<boolean> {
  const text = await page
    .evaluate((selector) => {
      const containers = document.querySelectorAll(selector);
      const container = containers.item(containers.length - 1);
      if (container?.getAttribute("data-finished") === "true") return "";
      const message = container?.closest('[data-testid="message_content"]');
      return (message?.textContent || container?.textContent || "").trim();
    }, RESULT_IMAGE_CONTENT)
    .catch(() => "");
  return text.includes("生成中") || text.includes("正在生成") || text.includes("生成图片中");
}

/** 免费额度用尽的页面文案（出现即应停止整批，明天再续） */
export function quotaExhaustedMessage(text: string): string | null {
  if (text.includes("次数用完") || text.includes("免费次数已用完")) return "今日图片生成免费次数已用完";
  if (text.includes("开通豆包专业版") && text.includes("创作额度")) return "免费额度用完，页面提示开通专业版/购买创作额度包";
  if (text.includes("创作额度不足")) return "创作额度不足";
  return null;
}

async function quotaCheck(page: Page): Promise<void> {
  const text = await page.evaluate(() => document.body.innerText).catch(() => "");
  const msg = quotaExhaustedMessage(text);
  if (msg) throw new Error("QUOTA_EXHAUSTED: " + msg);
}

export function createDoubao(ctx: BrowserContext): Platform {
  const page: Page = ctx.pages().find((p) => p.url().includes("doubao.com")) ?? ctx.pages()[0];

  const platform: Platform = {
    id: "doubao",

    async ensureLogin(timeoutMs = 180_000) {
      await page.bringToFront();
      if (!page.url().includes("doubao.com")) await page.goto(CHAT_URL, { waitUntil: "domcontentloaded" });
      await page.waitForTimeout(3000);
      const deadline = Date.now() + timeoutMs;
      while (Date.now() < deadline) {
        const loggedIn = await page
          .getByRole("button", { name: /^用户/ })
          .first()
          .isVisible()
          .catch(() => false);
        if (loggedIn) return;
        console.log("[doubao] 未检测到登录态，请在打开的窗口中登录（扫码/手机号）…");
        await page.waitForTimeout(10_000);
      }
      throw new Error("doubao 登录等待超时");
    },

    async ensureImageSession() {
      await page.bringToFront();
      // 判定是否已在图像生成会话：composer 工具条出现「模型」按钮
      const inSession = async () =>
        page.getByRole("button", { name: "模型" }).first().isVisible().catch(() => false);
      if (await inSession()) return;
      const activate = async () => {
        await page.goto(CHAT_URL, { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(3000);
        await page.getByRole("button", { name: "图像生成" }).first().click();
        await page.waitForTimeout(2500);
      };
      await activate();
      for (let i = 0; i < 3 && !(await inSession()); i++) {
        await page.waitForTimeout(3000);
        if (i === 1) await activate();
      }
      if (!(await inSession())) throw new Error("未能进入图像生成会话（找不到「模型」按钮）");
    },

    async setRatio(ratio: string) {
      // 生成结束后编辑器可能需要滚动恢复：滚动 + 多次重试
      for (let attempt = 0; attempt < 3; attempt++) {
        const ratioBtn = page.getByRole("button", { name: "比例" }).first();
        const visible = await ratioBtn.isVisible().catch(() => false);
        if (visible) {
          const label = await ratioBtn.innerText().catch(() => "");
          if (label.replace(/\s+/g, " ").includes(ratio)) return;
          await ratioBtn.scrollIntoViewIfNeeded().catch(() => {});
          await ratioBtn.click();
          await page.waitForTimeout(1200);
          await page.getByRole("button", { name: ratio, exact: true }).first().click();
          await page.waitForTimeout(600);
          await page.keyboard.press("Escape"); // 必须关菜单，否则浮层挡住输入框
          await page.waitForTimeout(800);
          return;
        }
        // 尝试唤回输入区：滚动到顶部/底部 + 点一下正文输入框
        await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight)).catch(() => {});
        await page.locator("div.tiptap.ProseMirror[contenteditable=true]").first().click().catch(() => {});
        await page.waitForTimeout(2000);
      }
      // 生成结束后按钮可能收起；会话会保留上次比例，沿用即可（不中断出图）
      console.log("[ratio] 「比例」按钮不可见，沿用会话当前比例");
    },

    async ensureModel(model?: string) {
      const want = model ?? FREE_MODEL;
      const modelBtn = page.getByRole("button", { name: "模型" }).first();
      await modelBtn.waitFor({ state: "visible", timeout: 15_000 });
      const label = await modelBtn.innerText();
      if (label.replace(/\s+/g, " ").includes(want)) return want;
      await page.getByRole("button", { name: "模型" }).first().click();
      await page.waitForTimeout(1500);
      await page.getByText(want, { exact: false }).first().click();
      await page.waitForTimeout(1000);
      await page.keyboard.press("Escape");
      await page.waitForTimeout(500);
      return want;
    },

    async generate(job: GenJob, seen: Set<string>, timeoutMs = 300_000): Promise<GenResult[]> {
      if (job.ratio) await platform.setRatio(job.ratio);
      const prompt = stripFrontmatter(fs.readFileSync(job.promptFile, "utf8"));

      // Capture the current result container before sending. Older messages that
      // become visible during rendering must never be treated as this result.
      for (const image of await latestResultImages(page)) seen.add(generatedImageKey(image.src));

      const composer = page.locator("div.tiptap.ProseMirror[contenteditable=true]").first();
      await composer.click();
      await page.waitForTimeout(400);
      await page.keyboard.insertText(prompt);
      await page.waitForTimeout(600);
      await page.keyboard.press("Enter");
      await page.waitForTimeout(4000);
      await quotaCheck(page);

      const deadline = Date.now() + timeoutMs;
      let news: ImageCandidate[] = [];
      let stable = 0;
      let lastSignature = "";
      let timedOut = false;
      while (Date.now() < deadline) {
        news = pickBestResultImages(await latestResultImages(page)).filter(
          (image) => !seen.has(generatedImageKey(image.src)),
        );
        if (news.length > 0) {
          const signature = news
            .map((image) => `${generatedImageKey(image.src)}:${image.w}x${image.h}`)
            .join("|");
          const allHighRes = news.every((image) => image.w >= HIGH_RES_MIN_WIDTH);
          stable = allHighRes && signature === lastSignature ? stable + 1 : 0;
          if (stable >= 2 && !(await isBusy(page))) break;
          lastSignature = signature;
        }
        await quotaCheck(page);
        await page.waitForTimeout(3000);
      }
      if (Date.now() >= deadline) timedOut = true;

      // Only original-resolution images are downloadable results. If the page
      // finished but a stale status kept us polling, preserve usable output.
      const usable = news.filter((image) => image.w >= HIGH_RES_MIN_WIDTH);
      if (usable.length === 0) {
        const dimensions = news.map((image) => `${image.w}x${image.h}`).join(", ") || "无候选图";
        throw new Error(
          `出图超时（${timeoutMs}ms）：${job.outFile}。未发现宽度 >= ${HIGH_RES_MIN_WIDTH} 的原图，候选：${dimensions}`,
        );
      }
      if (timedOut) {
        console.log(`    WARN ${path.basename(job.outFile)} 等待原图超时，已保存可用高清结果`);
      }
      for (const image of await latestResultImages(page)) seen.add(generatedImageKey(image.src));

      const results = await Promise.all(
        usable.map(async (n, i) => {
          const resp = await ctx.request.get(n.src, { timeout: 60_000 });
          if (!resp.ok()) throw new Error(`下载失败 HTTP ${resp.status()}：${n.src}`);
          const buf = await resp.body();
          const ct = resp.headers()["content-type"] ?? "";
          const ext = ct.includes("jpeg") || ct.includes("jpg") ? ".jpg" : ct.includes("webp") ? ".webp" : ".png";
          const stem = job.outFile.replace(/\.(png|jpe?g|webp)$/i, "");
          const finalPath =
            i === 0
              ? job.outFile.endsWith(ext)
                ? job.outFile
                : job.outFile + ext
              : `${stem}-${i + 1}${ext}`;
          fs.mkdirSync(path.dirname(finalPath), { recursive: true });
          fs.writeFileSync(finalPath, buf);
          return { outFile: finalPath, width: n.w, height: n.h, bytes: buf.byteLength };
        })
      );
      return results;
    },
  };
  return platform;
}
