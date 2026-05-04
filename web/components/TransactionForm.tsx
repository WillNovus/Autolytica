import { COUNTRIES, ASSET_TYPES } from "@/lib/constants";

export interface FormValues {
  amount: number;
  asset_type: string;
  origin_country: string;
  destination_country: string;
  parties: string;
  documents: string;
  mixer_used: boolean;
  wallet_age_days: number;
  customer_name: string;
  account_age_days: number;
}

interface Props {
  values: FormValues;
  onChange: (values: FormValues) => void;
}

const inputCls =
  "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 bg-white";

const labelCls = "block text-sm font-semibold text-slate-700 mb-1";

export function TransactionForm({ values, onChange }: Props) {
  function set<K extends keyof FormValues>(field: K, value: FormValues[K]) {
    onChange({ ...values, [field]: value });
  }

  return (
    <div className="space-y-4">
      <div>
        <label className={labelCls}>Amount (USD)</label>
        <input
          type="number"
          value={values.amount}
          min={0}
          onChange={(e) => set("amount", Number(e.target.value))}
          className={inputCls}
        />
      </div>

      <div>
        <label className={labelCls}>Asset Type</label>
        <select
          value={values.asset_type}
          onChange={(e) => set("asset_type", e.target.value)}
          className={inputCls}
        >
          {ASSET_TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className={labelCls}>Origin</label>
          <select
            value={values.origin_country}
            onChange={(e) => set("origin_country", e.target.value)}
            className={inputCls}
          >
            {COUNTRIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className={labelCls}>Destination</label>
          <select
            value={values.destination_country}
            onChange={(e) => set("destination_country", e.target.value)}
            className={inputCls}
          >
            {COUNTRIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div>
        <label className={labelCls}>
          Parties{" "}
          <span className="text-slate-400 font-normal">(comma-separated)</span>
        </label>
        <input
          type="text"
          value={values.parties}
          onChange={(e) => set("parties", e.target.value)}
          placeholder="acme_corp, another_entity"
          className={inputCls}
        />
      </div>

      <div>
        <label className={labelCls}>
          Documents{" "}
          <span className="text-slate-400 font-normal">(comma-separated)</span>
        </label>
        <input
          type="text"
          value={values.documents}
          onChange={(e) => set("documents", e.target.value)}
          placeholder="invoice.pdf, shipping_manifest.pdf"
          className={inputCls}
        />
      </div>

      {values.asset_type === "CRYPTO" && (
        <div className="border border-indigo-200 bg-indigo-50/60 rounded-xl p-4 space-y-3">
          <p className="text-xs font-bold text-indigo-600 uppercase tracking-wider">
            Crypto Details
          </p>
          <label className="flex items-center gap-2.5 cursor-pointer">
            <input
              type="checkbox"
              checked={values.mixer_used}
              onChange={(e) => set("mixer_used", e.target.checked)}
              className="w-4 h-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            <span className="text-sm text-slate-700">Mixer / Tumbler Used</span>
          </label>
          <div>
            <label className={labelCls}>Wallet Age (days)</label>
            <input
              type="number"
              value={values.wallet_age_days}
              min={0}
              onChange={(e) => set("wallet_age_days", Number(e.target.value))}
              className={inputCls}
            />
          </div>
        </div>
      )}

      <div className="border-t border-slate-200 pt-4">
        <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">
          Customer
        </p>
        <div className="space-y-3">
          <div>
            <label className={labelCls}>Customer / Entity Name</label>
            <input
              type="text"
              value={values.customer_name}
              onChange={(e) => set("customer_name", e.target.value)}
              placeholder="e.g. john_smith_ltd"
              className={inputCls}
            />
          </div>
          <div>
            <label className={labelCls}>Account Age (days)</label>
            <input
              type="number"
              value={values.account_age_days}
              min={0}
              onChange={(e) => set("account_age_days", Number(e.target.value))}
              className={inputCls}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
