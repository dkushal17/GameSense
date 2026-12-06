import { create } from "zustand";

/** Which player's card is open (B10). Any feature can open it without importing the card. */
export interface PlayerCardState {
  playerId: string | null;
  open: (playerId: string) => void;
  close: () => void;
}

export const usePlayerCard = create<PlayerCardState>()((set) => ({
  playerId: null,
  open: (playerId) => set({ playerId }),
  close: () => set({ playerId: null }),
}));
