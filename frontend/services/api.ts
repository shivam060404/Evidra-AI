export function service(bank: string, role: string) {
  return async function request(path: string, body?: unknown) {
    const res = await fetch("/api/v1/" + path, {
      cache: "no-store",
      headers: {
        "X-Bank": bank,
        "X-Role": role,
        ...(body
          ? {
              "Content-Type": "application/json",
              "Idempotency-Key": crypto.randomUUID(),
            }
          : {}),
      },
      ...(body ? { method: "POST", body: JSON.stringify(body) } : {}),
    });
    if (!res.ok) {
      const e = await res.json().catch(() => null);
      throw Object.assign(
        Error(
          typeof e?.detail === "string"
            ? e.detail
            : "Request failed (" + res.status + ")",
        ),
        { status: res.status },
      );
    }
    return res;
  };
}
export async function download(res: Response, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(await res.blob());
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
