import assert from "node:assert/strict";
import { createHash, createHmac } from "node:crypto";
import test from "node:test";
import { signSettlementAllocation, WiseClient, WiseError } from "../src/index.js";

test("the signature covers the actual multipart command and file without retrying settlement", async () => {
  const command = { paymentReference: "páy-01", expectedTotalAmount: 12.5, currency: "GBP" };
  const file = Buffer.from("id,amount\r\n1,12.50\r\n");
  const secret = "test secret ";
  let calls = 0;
  const logs: string[] = [];
  const log = (...args: unknown[]) => { logs.push(JSON.stringify(args)); };
  const logging = { level: "debug" as const, silent: false, logger: { debug: log, info: log, warn: log, error: log } };
  const client = new WiseClient({ accessToken: "partner", logging, fetch: async (url, init) => {
    calls++;
    assert.equal(String(url), "https://api.wise-sandbox.com/2026Q4/settlement/allocations");
    const request = new Request(url, init);
    const fields = await request.formData();
    const json = fields.get("command");
    const upload = fields.get("file");
    assert(typeof json === "string" && upload instanceof Blob);
    assert.deepEqual(JSON.parse(json), command);
    const bytes = Buffer.from(await upload.arrayBuffer());
    assert.deepEqual(bytes, file);
    const timestamp = request.headers.get("X-Signature-Timestamp");
    assert(timestamp && /^\d+$/.test(timestamp));
    const parts = [json, bytes].map((value) => createHash("sha256").update(value).digest("hex"));
    const expected = createHmac("sha256", secret).update([timestamp, ...parts].join(".")).digest("hex");
    assert.equal(request.headers.get("X-Signature"), expected);
    assert.equal(request.headers.get("Authorization"), "Bearer partner");
    return Response.json({}, { status: 503 });
  } });
  assert.throws(() => signSettlementAllocation("", command, file), TypeError);
  const signed = signSettlementAllocation(secret, command, file);
  await assert.rejects(client.settlement.createAllocation({ command, file, ...signed }),
    (error: WiseError) => error.statusCode === 503);
  assert.equal(calls, 1);
  const output = logs.join("");
  assert(output.includes("[REDACTED]"));
  assert(!output.includes(signed["X-Signature"]) && !output.includes(signed["X-Signature-Timestamp"]));
});
