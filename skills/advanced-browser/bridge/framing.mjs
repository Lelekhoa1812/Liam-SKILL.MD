// Chrome native messaging framing: a 4-byte little-endian length, then UTF-8 JSON.
// Chrome accepts at most 1 MiB from a host and sends at most 64 MiB to it.

export const MAX_TO_BROWSER = 1024 * 1024;
export const MAX_FROM_BROWSER = 64 * 1024 * 1024;

export function encodeFrame(message) {
  const body = Buffer.from(JSON.stringify(message), "utf8");
  if (body.length > MAX_TO_BROWSER) throw new Error(`message of ${body.length} bytes exceeds the 1 MiB native messaging limit`);
  const header = Buffer.alloc(4);
  header.writeUInt32LE(body.length, 0);
  return Buffer.concat([header, body]);
}

// Incremental decoder: feed chunks, get back whole messages. Throws on an oversize or bad frame.
export class FrameDecoder {
  constructor(limit = MAX_FROM_BROWSER) {
    this.buffer = Buffer.alloc(0);
    this.limit = limit;
  }

  push(chunk) {
    this.buffer = Buffer.concat([this.buffer, chunk]);
    const messages = [];
    while (this.buffer.length >= 4) {
      const length = this.buffer.readUInt32LE(0);
      if (length > this.limit) throw new Error(`frame of ${length} bytes exceeds the limit of ${this.limit}`);
      if (this.buffer.length < 4 + length) break;
      const body = this.buffer.subarray(4, 4 + length).toString("utf8");
      this.buffer = this.buffer.subarray(4 + length);
      try {
        messages.push(JSON.parse(body));
      } catch {
        throw new Error("frame did not contain valid JSON");
      }
    }
    return messages;
  }
}

// Newline-delimited JSON for the local socket between the host and the server.
export class LineDecoder {
  constructor(limit = MAX_FROM_BROWSER) {
    this.text = "";
    this.limit = limit;
  }

  push(chunk) {
    this.text += chunk.toString("utf8");
    if (this.text.length > this.limit) throw new Error("line exceeds the limit");
    const messages = [];
    let index;
    while ((index = this.text.indexOf("\n")) >= 0) {
      const line = this.text.slice(0, index).trim();
      this.text = this.text.slice(index + 1);
      if (!line) continue;
      try {
        messages.push(JSON.parse(line));
      } catch {
        throw new Error("line was not valid JSON");
      }
    }
    return messages;
  }
}
