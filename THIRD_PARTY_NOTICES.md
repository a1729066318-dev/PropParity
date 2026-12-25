# Third-party software

PropParity code and its original examples are distributed under the [MIT license](LICENSE).

The offline parser includes the unmodified `lib/typescript.js` from
[Microsoft TypeScript 5.9.3](https://www.npmjs.com/package/typescript/v/5.9.3).
It runs in a separate local Node.js process. Copyright Microsoft Corporation.
The upstream package supplies its [Apache 2.0 license](src/propparity/vendor/LICENSE.txt)
and [third-party notices](src/propparity/vendor/ThirdPartyNoticeText.txt).
Both are distributed alongside the compiler. Retain these files when redistributing it.

The PyPI metadata expression reflects both the original project and the bundled
compiler. Python and Node.js are external prerequisites. No upstream component
library is bundled with the scanner.
