# Migrating from other Wise clients

This package has its own generated API and is not a drop-in replacement for
`wise-sdk` packages from other repositories. Install `@mmzaini/wise-sdk` on npm
or `wise-sdk` on PyPI, and use the [endpoint map](naming-map.md) to find each method.

| Concern | This SDK |
| --- | --- |
| Client | `WiseClient` / `WiseClient` or `AsyncWiseClient` |
| Default environment | Sandbox; production is explicit |
| Token | `accessToken` / `access_token`, or `WISE_ACCESS_TOKEN` |
| Methods | Resource groups with camelCase in TypeScript and snake_case in Python |
| Response | Typed endpoint data; raw metadata is opt-in |
| Large IDs | `number \| bigint` in TypeScript, `int` in Python |
| Money | Wise's documented major currency units |
| Pagination | One page per list call; explicit lazy iterators |
| Retries | Eligible reads only; never writes or token exchanges |
| API version | Pinned quarterly URLs; separate card hosts |

Review authentication and return shapes when replacing a client. A personal token
does not grant partner access. The OAuth, mTLS and SCA setup is described in
[authentication](authentication.md).

Check how your existing integration handles Wise profiles, currency balances,
dynamic recipient requirements and major-unit amounts. Preserve transfer
idempotency keys and review request signing before switching clients.

## Upgrading to 0.3.0

The default sandbox, production and mTLS API URLs now target Wise 2026Q4.
Update custom API endpoints too. Keep the separate card hosts unversioned.
Review the [Wise changelog](https://docs.wise.com/changelog) and the
[endpoint map](naming-map.md) before upgrading.

- Replace `accountDetails.get({ profileId })` with
  `balances.getAccountDetails({ id })` or `balances.get_account_details(id=...)`.
  Pass the **account details ID**, which is available on completed account
  details orders. The result is one `AccountDetails` object with a state and
  country-specific identification. Wise only supports GB, US and BE details
  here. Retain a 2026Q3 integration for other countries.
- The dispute form step endpoint (`disputes.submitStep` in TypeScript and
  `disputes.submit_step` in Python) is gone. For the hosted dispute flow use
  `linkRequests.createDispute` or `link_requests.create_dispute`.
- Transfer lists distinguish `standard` from `third_party` via `type`.
  On standard transfers use `quoteUuid` or `quote_uuid` for a quote UUID.
  The optional `quote` field on that variant is a numeric legacy ID.
- Comparisons require a bearer token. The public SAML endpoints omit the
  bearer token. Metadata is returned as XML text. As with other redirects,
  inspect the HTTP 302 error and its Location header for browser handoff.
  The SDK never follows it automatically.
- Settlement creation requires a partner token and a signature over both
  multipart fields. See [authentication](authentication.md#settlement-allocations).
- Review the new KYC submission variants and the direct debit and payin
  session request types for payment initiations before reusing saved requests.

Simulation methods are sandbox-only. Wise documents delivery updates as
available from 2026Q4, although its operation example names 2027Q1. The SDK
uses the configured API quarter. See the
[simulation reference](https://docs.wise.com/api-reference/simulation).
