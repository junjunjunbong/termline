// Some static hosts set Content-Encoding for gzip files and some serve the bytes as-is.
export async function decodedBytes(response) {
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return bytes;
  if (typeof window.DecompressionStream === "function") {
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }
  const {gunzipSync} = await import("./vendor/fflate-0.8.2/browser.mjs");
  return gunzipSync(bytes);
}
