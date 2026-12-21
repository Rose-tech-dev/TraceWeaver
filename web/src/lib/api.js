export async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      credentials: "same-origin",
      ...options,
      headers: {
        "Content-Type": "application/json",
        "X-Workspace": "TraceWeaver",
        ...options.headers,
      },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new Error(
      "TraceWeaver is not connected. Start Run-App.cmd, then open http://127.0.0.1:8412/.",
    );
  }

  const contentType = response.headers.get("content-type") || "";
  const raw = await response.text();
  let value = null;
  if (raw && contentType.includes("json")) {
    try {
      value = JSON.parse(raw);
    } catch {
      value = null;
    }
  }

  if (!response.ok || value === null) {
    const error = new Error(
      value?.error ||
        (response.ok
          ? "TraceWeaver returned an unexpected response. Open http://127.0.0.1:8412/ and reload."
          : "TraceWeaver server error (" + response.status + "). Start Run-App.cmd and reload."),
    );
    error.status = response.status;
    throw error;
  }
  return value;
}
export const post = (path, body) => api(path, { method: "POST", body });
export const timeLabel = (value) =>
  new Date(value).toLocaleTimeString("en-GB", {
    timeZone: "UTC",
    hour12: false,
  });
