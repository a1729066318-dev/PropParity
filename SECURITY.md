# Reporting a security concern

Use the repository's private reporting option when it is available.
If no private channel is listed, open a minimal contact request without sensitive
details. Do not include private source trees, credentials or full reports in a
public issue.

PropParity runs a local Node.js process with a bundled parser. It passes scanned
text over standard input and does not load the target's dependencies. The tool
does not provide a hardened sandbox or enforce a total input size limit. Keep
untrusted checkouts separate from sensitive material and run with only the
access needed to read the target. Reports may contain paths and API names.
