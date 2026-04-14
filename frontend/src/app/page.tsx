"use client";

import * as RadioGroup from "@radix-ui/react-radio-group";
import { useMemo, useRef, useState } from "react";

import { getApiBaseUrl } from "@/lib/env";
import type { Platform, SelectedPost } from "@/state/useFlowStore";
import { useFlowStore } from "@/state/useFlowStore";

const SAMPLE_POSTS: SelectedPost[] = [
  {
    platform: "linkedin",
    author: "Jordan (PM)",
    post_id: "li_001",
    content:
      "We shipped our biggest onboarding revamp this quarter. The surprise: fewer steps wasn’t the win — clearer intent was."
  },
  {
    platform: "x",
    author: "@buildfast",
    post_id: "x_001",
    content:
      "Hot take: most roadmaps are just comfort blankets. The hard part is saying no in public."
  },
  {
    platform: "reddit",
    author: "u/ops_guy",
    post_id: "rd_001",
    content:
      "What’s one engineering process you added that actually reduced incidents? Looking for ideas beyond more alerts."
  }
];

function StepHeader({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="mb-4">
      <div className="text-sm text-zinc-400">{subtitle}</div>
      <div className="text-xl font-semibold">{title}</div>
    </div>
  );
}

function Card({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-zinc-800 bg-zinc-950/50 p-5 shadow-[0_0_0_1px_rgba(255,255,255,0.02)]">
      {children}
    </div>
  );
}

function Button({
  children,
  onClick,
  disabled
}: {
  children: React.ReactNode;
  onClick?: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      disabled={disabled}
      onClick={onClick}
      className="inline-flex items-center justify-center rounded-xl bg-white px-4 py-2 text-sm font-medium text-zinc-900 disabled:cursor-not-allowed disabled:opacity-50"
    >
      {children}
    </button>
  );
}

function SecondaryButton({
  children,
  onClick,
  disabled
}: {
  children: React.ReactNode;
  onClick?: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      disabled={disabled}
      onClick={onClick}
      className="inline-flex items-center justify-center rounded-xl border border-zinc-800 bg-zinc-950 px-4 py-2 text-sm font-medium text-zinc-100 disabled:cursor-not-allowed disabled:opacity-50"
    >
      {children}
    </button>
  );
}

async function ingestText({
  uid,
  text
}: {
  uid: string;
  text: string;
}): Promise<{ corpus: string }> {
  const res = await fetch(`${getApiBaseUrl()}/api/voice-profile/text`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ uid, text, source: "paste" })
  });
  if (!res.ok) throw new Error(await res.text());
  const json = (await res.json()) as { corpus: string };
  return json;
}

async function ingestUpload({
  uid,
  file
}: {
  uid: string;
  file: File;
}): Promise<{ corpus: string }> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(
    `${getApiBaseUrl()}/api/voice-profile/upload?uid=${encodeURIComponent(uid)}`,
    { method: "POST", body: form }
  );
  if (!res.ok) throw new Error(await res.text());
  const json = (await res.json()) as { corpus: string };
  return json;
}

async function generateCommentSse({
  uid,
  voice_corpus,
  post_content,
  platform,
  onToken
}: {
  uid: string;
  voice_corpus: string;
  post_content: string;
  platform: Platform;
  onToken: (t: string) => void;
}) {
  const res = await fetch(`${getApiBaseUrl()}/api/generate-comment`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ uid, voice_corpus, post_content, platform })
  });
  if (!res.ok) throw new Error(await res.text());
  if (!res.body) throw new Error("Missing response body");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let idx: number;
    // SSE frames separated by blank line
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const frame = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      const line = frame
        .split("\n")
        .find((l) => l.startsWith("data: "));
      if (!line) continue;
      const data = line.slice("data: ".length);
      if (data === "[[DONE]]") return;
      onToken(data);
    }
  }
}

export default function HomePage() {
  const uid = useFlowStore((s) => s.uid);
  const setUid = useFlowStore((s) => s.setUid);
  const voiceCorpus = useFlowStore((s) => s.voiceCorpus);
  const setVoiceCorpus = useFlowStore((s) => s.setVoiceCorpus);
  const selectedPost = useFlowStore((s) => s.selectedPost);
  const setSelectedPost = useFlowStore((s) => s.setSelectedPost);
  const generatedComment = useFlowStore((s) => s.generatedComment);
  const setGeneratedComment = useFlowStore((s) => s.setGeneratedComment);
  const resetGenerated = useFlowStore((s) => s.resetGenerated);

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastSavedAt, setLastSavedAt] = useState<string | null>(null);
  const [backendStatus, setBackendStatus] = useState<
    { ok: true; url: string; body: string } | { ok: false; url: string; error: string } | null
  >(null);

  const [pasteText, setPasteText] = useState("");
  const uploadRef = useRef<HTMLInputElement | null>(null);

  const postsByPlatform = useMemo(() => {
    const map = new Map<Platform, SelectedPost[]>();
    for (const p of SAMPLE_POSTS) {
      const arr = map.get(p.platform) ?? [];
      arr.push(p);
      map.set(p.platform, arr);
    }
    return map;
  }, []);

  async function onIngestPaste() {
    setBusy(true);
    setError(null);
    try {
      const r = await ingestText({ uid, text: pasteText });
      setVoiceCorpus(r.corpus);
      setLastSavedAt(new Date().toLocaleString());
      setStep(2);
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Failed to ingest";
      setError(
        msg.includes("Failed to fetch")
          ? `${msg} (Browser blocked the request — usually CORS or wrong backend URL.)`
          : msg
      );
    } finally {
      setBusy(false);
    }
  }

  async function onIngestUpload() {
    const file = uploadRef.current?.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const r = await ingestUpload({ uid, file });
      setVoiceCorpus(r.corpus);
      setLastSavedAt(new Date().toLocaleString());
      setStep(2);
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Failed to ingest";
      setError(
        msg.includes("Failed to fetch")
          ? `${msg} (Browser blocked the request — usually CORS or wrong backend URL.)`
          : msg
      );
    } finally {
      setBusy(false);
    }
  }

  async function onGenerate() {
    if (!selectedPost) return;
    setBusy(true);
    setError(null);
    resetGenerated();
    try {
      await generateCommentSse({
        uid,
        voice_corpus: voiceCorpus,
        post_content: selectedPost.content,
        platform: selectedPost.platform,
        onToken: (t) => setGeneratedComment(useFlowStore.getState().generatedComment + t)
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to generate");
    } finally {
      setBusy(false);
    }
  }

  async function onCopy() {
    await navigator.clipboard.writeText(generatedComment);
  }

  async function testBackend() {
    const url = `${getApiBaseUrl()}/healthz`;
    setBackendStatus(null);
    setError(null);
    try {
      const res = await fetch(url, { method: "GET" });
      const text = await res.text();
      if (!res.ok) {
        setBackendStatus({ ok: false, url, error: `HTTP ${res.status}: ${text}` });
        return;
      }
      setBackendStatus({ ok: true, url, body: text });
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setBackendStatus({ ok: false, url, error: msg });
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <div className="mb-8">
        <div className="text-sm text-zinc-400">MVP</div>
        <div className="text-3xl font-semibold tracking-tight">
          Voice-matched comments
        </div>
        <div className="mt-2 text-zinc-300">
          Ingest your writing → pick a post → stream a comment in your voice.
        </div>
      </div>

      <div className="mb-6 flex items-center gap-3">
        <div className="text-sm text-zinc-400">UID</div>
        <input
          value={uid}
          onChange={(e) => setUid(e.target.value)}
          className="w-64 rounded-xl border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 outline-none focus:border-zinc-600"
        />
        <div className="text-xs text-zinc-500">
          (MVP: manual; OAuth later)
        </div>
      </div>

      <div className="mb-6 flex flex-wrap items-center gap-3 text-xs text-zinc-400">
        <div>
          Backend: <span className="text-zinc-200">{getApiBaseUrl()}</span>
        </div>
        <SecondaryButton disabled={busy} onClick={testBackend}>
          Test backend connection
        </SecondaryButton>
        {backendStatus ? (
          backendStatus.ok ? (
            <div className="rounded-lg border border-emerald-900/60 bg-emerald-950/30 px-2 py-1 text-emerald-200">
              OK ({backendStatus.url}): {backendStatus.body}
            </div>
          ) : (
            <div className="rounded-lg border border-red-900/60 bg-red-950/30 px-2 py-1 text-red-200">
              Failed ({backendStatus.url}): {backendStatus.error}
            </div>
          )
        ) : null}
      </div>

      {error ? (
        <div className="mb-6 rounded-xl border border-red-900/60 bg-red-950/40 p-3 text-sm text-red-200">
          {error}
        </div>
      ) : null}

      <div className="grid gap-5">
        <Card>
          <StepHeader title="Step 1 — Voice ingestion" subtitle="Build the corpus" />
          <div className="grid gap-3">
            <textarea
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              placeholder="Paste emails, posts, Slack messages…"
              className="h-32 w-full resize-none rounded-xl border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 outline-none focus:border-zinc-600"
            />
            <div className="flex items-center gap-3">
              <Button
                disabled={busy || !pasteText.trim()}
                onClick={onIngestPaste}
              >
                Save pasted text
              </Button>
              {lastSavedAt ? (
                <div className="text-xs text-zinc-500">
                  Saved at <span className="text-zinc-300">{lastSavedAt}</span> to{" "}
                  <span className="text-zinc-300">
                    users/{uid}/voiceProfile/current
                  </span>
                </div>
              ) : (
                <div className="text-xs text-zinc-500">
                  Will save to{" "}
                  <span className="text-zinc-300">
                    users/{uid}/voiceProfile/current
                  </span>
                </div>
              )}
            </div>

            <div className="mt-4 border-t border-zinc-900 pt-4">
              <div className="text-sm font-medium">Upload LLM export</div>
              <div className="mt-2 flex items-center gap-3">
                <input
                  ref={uploadRef}
                  type="file"
                  accept=".json,.zip"
                  className="block w-full text-sm text-zinc-300 file:mr-4 file:rounded-xl file:border-0 file:bg-zinc-100 file:px-4 file:py-2 file:text-sm file:font-medium file:text-zinc-900"
                />
                <SecondaryButton disabled={busy} onClick={onIngestUpload}>
                  Parse + save
                </SecondaryButton>
              </div>
              <div className="mt-2 text-xs text-zinc-500">
                Supports Claude JSON export and ChatGPT ZIP (conversations.json).
              </div>
            </div>
          </div>

          <div className="mt-5 rounded-xl border border-zinc-900 bg-zinc-950 p-3 text-xs text-zinc-400">
            Corpus chars:{" "}
            <span className="text-zinc-200">{voiceCorpus.length}</span>
          </div>
        </Card>

        <Card>
          <StepHeader
            title="Step 2 — Pick a post"
            subtitle="Curated samples (MVP)"
          />

          <RadioGroup.Root
            className="grid gap-3"
            value={selectedPost?.post_id ?? ""}
            onValueChange={(v) => {
              const hit = SAMPLE_POSTS.find((p) => p.post_id === v) ?? null;
              setSelectedPost(hit);
            }}
          >
            {(["linkedin", "x", "reddit"] as Platform[]).map((platform) => (
              <div key={platform} className="rounded-xl border border-zinc-900 p-3">
                <div className="mb-2 text-xs uppercase tracking-wide text-zinc-500">
                  {platform}
                </div>
                <div className="grid gap-2">
                  {(postsByPlatform.get(platform) ?? []).map((p) => (
                    <label
                      key={p.post_id}
                      className="flex cursor-pointer gap-3 rounded-xl border border-zinc-900 bg-zinc-950/60 p-3 hover:border-zinc-700"
                    >
                      <RadioGroup.Item
                        value={p.post_id}
                        className="mt-1 h-4 w-4 rounded-full border border-zinc-600"
                      >
                        <RadioGroup.Indicator className="h-full w-full rounded-full bg-white" />
                      </RadioGroup.Item>
                      <div className="min-w-0">
                        <div className="text-sm text-zinc-200">{p.author}</div>
                        <div className="mt-1 text-sm text-zinc-300">
                          {p.content}
                        </div>
                      </div>
                    </label>
                  ))}
                </div>
              </div>
            ))}
          </RadioGroup.Root>

          <div className="mt-4 flex items-center gap-3">
            <Button
              disabled={busy || !voiceCorpus.trim() || !selectedPost}
              onClick={() => setStep(3)}
            >
              Continue to generation
            </Button>
            {!voiceCorpus.trim() ? (
              <div className="text-xs text-zinc-500">
                Ingest a corpus first.
              </div>
            ) : null}
          </div>
        </Card>

        <Card>
          <StepHeader
            title="Step 3 — Generate a comment"
            subtitle="Streams from Claude via FastAPI SSE"
          />
          {selectedPost ? (
            <div className="mb-4 rounded-xl border border-zinc-900 bg-zinc-950/40 p-3 text-sm text-zinc-300">
              <div className="text-xs text-zinc-500">Commenting on</div>
              <div className="mt-1">{selectedPost.content}</div>
            </div>
          ) : (
            <div className="mb-4 text-sm text-zinc-500">
              Pick a post in Step 2.
            </div>
          )}

          <div className="flex items-center gap-3">
            <Button
              disabled={busy || step !== 3 || !selectedPost || !voiceCorpus.trim()}
              onClick={onGenerate}
            >
              {busy ? "Generating…" : "Generate"}
            </Button>
            <SecondaryButton disabled={!generatedComment.trim()} onClick={onCopy}>
              Copy
            </SecondaryButton>
            <SecondaryButton
              disabled={busy || !selectedPost}
              onClick={() => {
                resetGenerated();
                setError(null);
              }}
            >
              Clear
            </SecondaryButton>
          </div>

          <div className="mt-4 min-h-[120px] whitespace-pre-wrap rounded-xl border border-zinc-900 bg-zinc-950 p-3 text-sm text-zinc-100">
            {generatedComment || (
              <span className="text-zinc-600">
                Your comment will appear here as it streams…
              </span>
            )}
          </div>
        </Card>
      </div>
    </main>
  );
}

