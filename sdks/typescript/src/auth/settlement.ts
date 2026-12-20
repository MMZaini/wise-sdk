import { createHash, createHmac } from "node:crypto";
import type { CreateAllocationSettlementRequest, SettlementAllocationRequest } from "../generated/api/index.js";
import { toJson } from "../json.js";

/** Sign the same command and binary file passed to settlement.createAllocation. */
export function signSettlementAllocation(secret: string, command: SettlementAllocationRequest, file: Uint8Array):
  Pick<CreateAllocationSettlementRequest, "X-Signature" | "X-Signature-Timestamp"> {
  if (!secret) throw new TypeError("A settlement signing secret is required");
  const timestamp = Math.floor(Date.now() / 1000).toString();
  const commandHash = createHash("sha256").update(toJson(command)).digest("hex");
  const fileHash = createHash("sha256").update(file).digest("hex");
  const signature = createHmac("sha256", secret).update(`${timestamp}.${commandHash}.${fileHash}`).digest("hex");
  return { "X-Signature": signature, "X-Signature-Timestamp": timestamp };
}
