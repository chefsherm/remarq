import { create } from "zustand";

export type Platform = "linkedin" | "x" | "reddit";

export type SelectedPost = {
  platform: Platform;
  author: string;
  content: string;
  post_id: string;
};

const DEFAULT_POST: SelectedPost = {
  platform: "linkedin",
  author: "Jordan (PM)",
  content: "We shipped our biggest onboarding revamp this quarter. The surprise: fewer steps wasn't the win — clearer intent was.",
  post_id: "li_001"
};

type FlowState = {
  uid: string;
  voiceCorpus: string;
  selectedPost: SelectedPost | null;
  generatedComment: string;
  setUid: (uid: string) => void;
  setVoiceCorpus: (corpus: string) => void;
  setSelectedPost: (post: SelectedPost | null) => void;
  setGeneratedComment: (comment: string) => void;
  resetGenerated: () => void;
};

export const useFlowStore = create<FlowState>((set) => ({
  uid: "demo-user",
  voiceCorpus: "",
  selectedPost: DEFAULT_POST,
  generatedComment: "",
  setUid: (uid) => set({ uid }),
  setVoiceCorpus: (voiceCorpus) => set({ voiceCorpus }),
  setSelectedPost: (selectedPost) => set({ selectedPost }),
  setGeneratedComment: (generatedComment) => set({ generatedComment }),
  resetGenerated: () => set({ generatedComment: "" })
}));
