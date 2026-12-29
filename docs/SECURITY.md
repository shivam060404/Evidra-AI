# Demo security boundary

In ACCESS_MODE=demo a random cookie selects a workspace with two organizations. Role switching deliberately simulates separate membership identities in one browser. This permits one person to demonstrate both sides. It cannot enforce real separation of duties. Use ACCESS_MODE=private for the controlled synthetic pilot. Remote origins require private mode and HTTPS.

The private profile issues an HTTP-only session after a single-use invitation or a successful demo email and password sign-in. Session token digests are stored in the database. The backend keeps digests of the generated demo passwords in its runtime configuration. Server membership fixes both tenant and actor regardless of browser headers. Logout and operator rotation revoke access. Invitations are bearer secrets. Provisioning is an operator command without a public endpoint. Replace these synthetic accounts with institution-managed identity before handling real records.

Only bundled synthetic PDF bytes enter storage. The server selects object keys and rechecks SHA-256 before parsing. Staff source downloads require assignment. Recording consent is a separate speech request flag. The server retains confirmed text and no audio. Avoid any personal data or secrets. Access denials emit redacted logs. Session command limits are process-local.

Do not expose this stack directly to the internet. Require TLS, stronger session lifecycle, managed credentials, gateway-wide quotas, provider spend limits, database isolation tests, backup recovery tests and governance review first. MinIO credentials belong only to the disposable local demo. Never connect a live bank.
