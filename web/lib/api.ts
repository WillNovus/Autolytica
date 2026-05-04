async function post(path: string, body: unknown) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed: ${res.status}`);
  }
  return res.json();
}

export async function screenTransaction(data: unknown) {
  return post("/api/screen", data);
}

export async function queryInvestigation(question: string) {
  return post("/api/query", { question });
}

export async function fullAnalysis(data: unknown) {
  return post("/api/full", data);
}

export async function getCaseHistory() {
  const res = await fetch("/api/history");
  if (!res.ok) throw new Error(`Request failed: ${res.status}`);
  return res.json();
}
