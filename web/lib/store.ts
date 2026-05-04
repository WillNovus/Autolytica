import { create } from "zustand";
import { FormValues } from "@/components/TransactionForm";
import type { ScreenResult, QueryResult, FullResult } from "@/lib/types";

// --- Screen Store ---
interface ScreenState {
  form: FormValues;
  result: ScreenResult | null;
  error: string | null;
  setForm: (form: FormValues) => void;
  setResult: (result: ScreenResult | null) => void;
  setError: (error: string | null) => void;
}

const DEFAULT_SCREEN_FORM: FormValues = {
  amount: 50000,
  asset_type: "FIAT",
  origin_country: "US",
  destination_country: "GB",
  parties: "",
  documents: "",
  mixer_used: false,
  wallet_age_days: 365,
  customer_name: "john_smith_ltd",
  account_age_days: 365,
};

export const useScreenStore = create<ScreenState>((set) => ({
  form: DEFAULT_SCREEN_FORM,
  result: null,
  error: null,
  setForm: (form) => set({ form }),
  setResult: (result) => set({ result }),
  setError: (error) => set({ error }),
}));


// --- Investigate Store ---
interface InvestigateState {
  question: string;
  result: QueryResult | null;
  error: string | null;
  setQuestion: (question: string) => void;
  setResult: (result: QueryResult | null) => void;
  setError: (error: string | null) => void;
}

export const useInvestigateStore = create<InvestigateState>((set) => ({
  question: "",
  result: null,
  error: null,
  setQuestion: (question) => set({ question }),
  setResult: (result) => set({ result }),
  setError: (error) => set({ error }),
}));


// --- Full Analysis Store ---
interface FullState {
  form: FormValues;
  question: string;
  result: FullResult | null;
  error: string | null;
  setForm: (form: FormValues) => void;
  setQuestion: (question: string) => void;
  setResult: (result: FullResult | null) => void;
  setError: (error: string | null) => void;
}

const DEFAULT_FULL_FORM: FormValues = {
  ...DEFAULT_SCREEN_FORM,
  customer_name: "client_entity",
};

export const useFullStore = create<FullState>((set) => ({
  form: DEFAULT_FULL_FORM,
  question: "",
  result: null,
  error: null,
  setForm: (form) => set({ form }),
  setQuestion: (question) => set({ question }),
  setResult: (result) => set({ result }),
  setError: (error) => set({ error }),
}));
