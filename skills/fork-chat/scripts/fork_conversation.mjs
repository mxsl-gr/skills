#!/usr/bin/env node
/**
 * Soft-fork helper for the `fork-chat` skill.
 * Reads the handoff prompt from stdin and calls ConversationService/CreateConversation.
 */
import { readFileSync } from "node:fs";

function parseArgs(argv) {
  const opts = {
    title: "Parallel Fork",
    model: "pro",
    tags: ["forked"],
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--title" && argv[i + 1]) {
      opts.title = argv[++i];
    } else if (a === "--model" && argv[i + 1]) {
      opts.model = argv[++i];
    } else if (a === "--tag" && argv[i + 1]) {
      opts.tags.push(argv[++i]);
    }
  }
  return opts;
}

const addr = process.env.ANTIGRAVITY_LS_ADDRESS;
const csrf = process.env.ANTIGRAVITY_CSRF_TOKEN;
const projectId = process.env.ANTIGRAVITY_PROJECT_ID;
const sourceConversationId = process.env.ANTIGRAVITY_CONVERSATION_ID;

if (!addr || !csrf) {
  console.error("Error: ANTIGRAVITY_LS_ADDRESS or ANTIGRAVITY_CSRF_TOKEN is not set.");
  process.exit(1);
}

const opts = parseArgs(process.argv.slice(2));
const stdinPrompt = readFileSync(0, "utf8").trim();
if (!stdinPrompt) {
  console.error("Error: handoff prompt on stdin is empty.");
  process.exit(1);
}

const header = sourceConversationId
  ? `> Forked from [source conversation](conversation://${sourceConversationId})\n\n`
  : "";

const body = {
  title: opts.title,
  model: opts.model,
  tags: [...new Set(opts.tags)],
  prompt: [{ text: `${header}${stdinPrompt}` }],
};
if (projectId) {
  body.projectId = projectId;
}

const res = await fetch(`http://${addr}/product.v1.ConversationService/CreateConversation`, {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Connect-Protocol-Version": "1",
    "x-antigravity-csrf-token": csrf,
  },
  body: JSON.stringify(body),
});

const raw = await res.text();
if (!res.ok) {
  console.error(`CreateConversation failed (${res.status}): ${raw}`);
  process.exit(1);
}

const data = JSON.parse(raw);
const id = data?.conversation?.id;
if (!id) {
  console.error(`Unexpected response: ${raw}`);
  process.exit(1);
}

console.log(JSON.stringify({ id, title: opts.title, link: `conversation://${id}` }, null, 2));
