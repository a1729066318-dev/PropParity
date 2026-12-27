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

For GitHub Actions use an isolated, ephemeral runner with `contents: read` and
`persist-credentials: false`. Pin actions to reviewed commits and use a normal
`pull_request` trigger. Avoid privileged events, secrets and untrusted build
steps in the scan job. Use the upstream Action from a trusted revision when
scanning forks. A local `uses: ./` loads the checkout's own code. The Action
reads the working tree and optionally Git blobs at a full local commit SHA.
It sends annotations and a summary to the job log. It does not post comments.

Git comparisons read regular blobs in bounded batches. On Windows, a request
over 4 KiB uses a temporary file of object IDs as Git's standard input. It
closes after the command and contains no file contents or path names. Use a
trusted, writable system temporary directory. Total memory still depends on
the size of the selected source tree and the number of declarations.
