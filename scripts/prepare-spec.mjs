import assert from "node:assert/strict";
import { readFile, mkdir, writeFile } from "node:fs/promises";
import YAML from "yaml";

export async function prepareSpec(upstream) {
  const spec = structuredClone(upstream);
  const supplements = YAML.parse(await readFile("fern/supplements.yml", "utf8"));
  const download = supplements.statementDownloads;
  const base = upstream.paths[download.basePath];
  assert(base?.get?.responses?.["200"]?.content?.["application/json"], "Review the statement format supplement");
  assert(!spec.paths[download.path], "The statement download is now defined upstream; review the supplement");
  const item = structuredClone(base);
  item.get.operationId = download.operationId;
  item.get.summary = "Download a balance statement";
  item.get.description = `Download one of the statement formats documented at ${download.source}. Query parameters and errors match the JSON statement endpoint. XML uses CAMT.053.`;
  item.get.parameters ??= [];
  item.get.parameters.push({ name: "format", in: "path", required: true,
    description: "Statement file format. XML uses CAMT.053.", schema: { type: "string", enum: download.formats } });
  item.get.responses["200"].content = { "application/octet-stream": { schema: { type: "string", format: "binary" } } };
  item.get["x-wise-sdk-supplement"] = download.source;
  spec.paths[download.path] = item;

  // Keep the upstream security requirements in the endpoint inventory. Only
  // Fern's private copy needs these two wire-format adjustments.
  const generation = structuredClone(spec);
  const allocation = generation.paths["/settlement/allocations"].post;
  assert.deepEqual(allocation.security, [{ ClientCredentialsToken: [], HmacSignature: [], HmacSignatureTimestamp: [] }],
    "Review settlement authentication");
  for (const scheme of ["HmacSignature", "HmacSignatureTimestamp"]) {
    const definition = generation.components.securitySchemes[scheme];
    assert(definition?.type === "apiKey" && definition.in === "header" &&
      allocation.parameters.some((p) => p.in === "header" && p.name === definition.name && p.required),
      `Review settlement header ${scheme}`);
    // Fern drops required header parameters when the same names are also
    // declared as API keys. The override supplies the bearer scheme separately.
    delete generation.components.securitySchemes[scheme];
    for (const requirement of allocation.security) delete requirement[scheme];
  }

  // Fern treats the SAML media type as an empty response. Decode the document
  // as text. The client supplies the original Accept header on the wire.
  const metadata = generation.paths["/saml2/metadata"].get.responses["200"];
  const xml = metadata.content["application/samlmetadata+xml"];
  assert(xml?.schema.type === "string" && Object.keys(metadata.content).length === 1, "Review SAML metadata");
  metadata.content = { "text/plain": xml };

  await mkdir("fern/.generated", { recursive: true });
  await writeFile("fern/.generated/openapi.json", JSON.stringify(generation, null, 2) + "\n");
  return spec;
}
