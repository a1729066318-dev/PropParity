(function () {
  'use strict';

  const MAX_PATH_LEN = 360;
  const MAX_SPEC_LEN = 1024;
  const MAX_FILE_SIZE = 512 * 1024;
  const MAX_TOTAL_SIZE = 2 * 1024 * 1024;
  const MAX_SOURCE_FILES = 16;

  const SHA_RE = /^[0-9a-f]{40}$/;
  const SAFE_SEG_RE = /^[A-Za-z0-9._@-]+$/;

  const SOURCE_EXTS = ['.ts', '.tsx', '.js', '.jsx', '.vue'];
  const DOC_EXTS = ['.md', '.mdx'];

  const PKG_ROOTS = new Set([
    'packages',
    'apps',
    'modules',
    'libs',
    'projects',
    'workspaces',
  ]);

  const BANNED_DIRS = new Set([
    'docs',
    'doc',
    'documentation',
    'website',
    'examples',
    'example',
    'demo',
    'demos',
    'dist',
    'build',
    'vendor',
    'node_modules',
    'stories',
    'storybook',
    'tests',
    'test',
    '__tests__',
    'fixtures',
    'fixture',
    '__fixtures__',
    '__mocks__',
    'mocks',
    '__snapshots__',
    'coverage',
  ]);

  function rejectAll(requests) {
    return {
      paths: [],
      skipped: Array.isArray(requests) ? requests.length : 0,
    };
  }

  function hasExt(name, exts) {
    for (let i = 0; i < exts.length; i++) {
      if (name.endsWith(exts[i])) {
        return true;
      }
    }
    return false;
  }

  function parseSafePath(p) {
    if (typeof p !== 'string' || p.length === 0 || p.length > MAX_PATH_LEN) {
      return null;
    }
    const parts = p.split('/');
    for (let i = 0; i < parts.length; i++) {
      const seg = parts[i];
      if (seg.length === 0 || seg.charCodeAt(0) === 46 || !SAFE_SEG_RE.test(seg)) {
        return null;
      }
    }
    return parts;
  }

  function hasBannedDir(segments) {
    for (let i = 0; i < segments.length - 1; i++) {
      if (BANNED_DIRS.has(segments[i].toLowerCase())) {
        return true;
      }
    }
    return false;
  }

  function isBannedSourceFile(fileName) {
    const lower = fileName.toLowerCase();
    return (
      lower.endsWith('.d.ts') ||
      lower.endsWith('.min.js') ||
      lower.includes('.spec.') ||
      lower.includes('.test.') ||
      lower.includes('.stories.') ||
      lower.includes('.mock.')
    );
  }

  function isValidSourceSegments(segments) {
    const fileName = segments[segments.length - 1];
    if (!hasExt(fileName, SOURCE_EXTS)) {
      return false;
    }
    if (hasBannedDir(segments)) {
      return false;
    }
    if (isBannedSourceFile(fileName)) {
      return false;
    }
    return true;
  }

  function isValidBlobEntry(entry) {
    return (
      entry !== null &&
      typeof entry === 'object' &&
      entry.type === 'blob' &&
      (entry.mode === '100644' || entry.mode === '100755') &&
      typeof entry.sha === 'string' &&
      SHA_RE.test(entry.sha) &&
      typeof entry.size === 'number' &&
      Number.isSafeInteger(entry.size) &&
      entry.size >= 0
    );
  }

  function isValidTreeDir(entry) {
    return (
      entry !== null &&
      typeof entry === 'object' &&
      entry.type === 'tree' &&
      entry.mode === '040000' &&
      typeof entry.sha === 'string' &&
      SHA_RE.test(entry.sha)
    );
  }

  function hasInvalidAncestor(tree, segments) {
    let prefix = '';
    for (let i = 0; i < segments.length - 1; i++) {
      prefix = i === 0 ? segments[0] : prefix + '/' + segments[i];
      const anc = tree.get(prefix);
      if (anc !== undefined && !isValidTreeDir(anc)) {
        return true;
      }
    }
    return false;
  }

  function findPackageRootIndex(dirSegments) {
    for (let i = 0; i < dirSegments.length - 1; i++) {
      if (PKG_ROOTS.has(dirSegments[i])) {
        return i;
      }
    }
    return -1;
  }

  function samePackage(dirSegments, fromDirs, fromPkgIdx) {
    if (fromPkgIdx === -1) {
      return findPackageRootIndex(dirSegments) === -1;
    }
    if (dirSegments.length < fromPkgIdx + 2) {
      return false;
    }
    for (let i = 0; i <= fromPkgIdx + 1; i++) {
      if (dirSegments[i] !== fromDirs[i]) {
        return false;
      }
    }
    return true;
  }

  function resolveCandidates(tree, fromInfo, spec) {
    if (typeof spec !== 'string' || spec.length === 0 || spec.length > MAX_SPEC_LEN) {
      return null;
    }
    if (!(spec.startsWith('./') || spec.startsWith('../'))) {
      return null;
    }

    const rawParts = spec.split('/');
    const fromDirs = fromInfo.dirs;
    const fromPkgIdx = fromInfo.pkgIdx;
    const stack = fromDirs.slice();
    const lastIdx = rawParts.length - 1;

    for (let i = 0; i <= lastIdx; i++) {
      const seg = rawParts[i];
      if (seg === '.') {
        continue;
      }
      if (seg === '..') {
        if (stack.length === 0) {
          return null;
        }
        stack.pop();
        if (!samePackage(stack, fromDirs, fromPkgIdx)) {
          return null;
        }
      } else {
        if (seg.length === 0 || seg.charCodeAt(0) === 46 || !SAFE_SEG_RE.test(seg)) {
          return null;
        }
        stack.push(seg);
        if (i < lastIdx) {
          if (!samePackage(stack, fromDirs, fromPkgIdx)) {
            return null;
          }
          const dirEntry = tree.get(stack.join('/'));
          if (dirEntry !== undefined && !isValidTreeDir(dirEntry)) {
            return null;
          }
        }
      }
    }

    const lastRaw = rawParts[lastIdx];
    if (lastRaw === '.' || lastRaw === '..') {
      if (stack.length > 0) {
        const dirEntry = tree.get(stack.join('/'));
        if (dirEntry !== undefined && !isValidTreeDir(dirEntry)) {
          return null;
        }
      }
      const prefix = stack.length === 0 ? 'index' : stack.join('/') + '/index';
      const candidates = [];
      for (let i = 0; i < SOURCE_EXTS.length; i++) {
        candidates.push(prefix + SOURCE_EXTS[i]);
      }
      return { candidates: candidates, ignoreDirAtExact: false };
    }

    if (stack.length === 0) {
      return null;
    }

    const basePath = stack.join('/');
    const baseName = stack[stack.length - 1];

    if (baseName.endsWith('.js')) {
      if (baseName.toLowerCase().endsWith('.min.js')) {
        return null;
      }
      const stem = basePath.slice(0, -3);
      return {
        candidates: [basePath, stem + '.ts', stem + '.tsx'],
        ignoreDirAtExact: false,
      };
    }

    if (hasExt(baseName, SOURCE_EXTS)) {
      return {
        candidates: [basePath],
        ignoreDirAtExact: false,
      };
    }

    const candidates = [basePath];
    for (let i = 0; i < SOURCE_EXTS.length; i++) {
      candidates.push(basePath + SOURCE_EXTS[i]);
    }
    for (let i = 0; i < SOURCE_EXTS.length; i++) {
      candidates.push(basePath + '/index' + SOURCE_EXTS[i]);
    }
    return { candidates: candidates, ignoreDirAtExact: true };
  }

  function select(entries, seeds, requests) {
    if (!Array.isArray(requests)) {
      return { paths: [], skipped: 0 };
    }
    if (!Array.isArray(entries) || !Array.isArray(seeds) || seeds.length === 0) {
      return rejectAll(requests);
    }

    // Single pass over entries to build exact-case path index and forbid duplicate tree paths
    const tree = new Map();
    for (let i = 0; i < entries.length; i++) {
      const entry = entries[i];
      if (entry === null || typeof entry !== 'object') {
        return rejectAll(requests);
      }
      const p = entry.path;
      if (typeof p !== 'string' || p.length === 0 || tree.has(p)) {
        return rejectAll(requests);
      }
      tree.set(p, entry);
    }

    // Verify initial seeds against tree and budgets
    const selectedSet = new Set();
    const seedSourceMap = new Map();
    let sourceCount = 0;
    let totalBytes = 0;

    for (let i = 0; i < seeds.length; i++) {
      const seed = seeds[i];
      const segs = parseSafePath(seed);
      if (segs === null || selectedSet.has(seed)) {
        return rejectAll(requests);
      }
      if (hasInvalidAncestor(tree, segs)) {
        return rejectAll(requests);
      }
      const entry = tree.get(seed);
      if (!isValidBlobEntry(entry) || entry.size > MAX_FILE_SIZE) {
        return rejectAll(requests);
      }

      const fileName = segs[segs.length - 1];
      if (hasExt(fileName, DOC_EXTS)) {
        // Seed documents are allowed in docs/website/etc. and do not count toward source limit
        selectedSet.add(seed);
        totalBytes += entry.size;
      } else if (isValidSourceSegments(segs)) {
        selectedSet.add(seed);
        sourceCount++;
        totalBytes += entry.size;
        const dirs = segs.slice(0, -1);
        seedSourceMap.set(seed, {
          dirs: dirs,
          pkgIdx: findPackageRootIndex(dirs),
        });
      } else {
        return rejectAll(requests);
      }

      if (sourceCount > MAX_SOURCE_FILES || totalBytes > MAX_TOTAL_SIZE) {
        return rejectAll(requests);
      }
    }

    if (sourceCount === 0) {
      return rejectAll(requests);
    }

    // Process single-round requests in input order
    const paths = [];
    let skipped = 0;

    for (let i = 0; i < requests.length; i++) {
      const req = requests[i];
      if (req === null || typeof req !== 'object') {
        skipped++;
        continue;
      }
      const fromInfo = typeof req.from === 'string' ? seedSourceMap.get(req.from) : undefined;
      if (fromInfo === undefined) {
        skipped++;
        continue;
      }

      const resolved = resolveCandidates(tree, fromInfo, req.spec);
      if (resolved === null) {
        skipped++;
        continue;
      }

      const candidates = resolved.candidates;
      const ignoreDirAtExact = resolved.ignoreDirAtExact;
      let hitCount = 0;
      let matchedPath = null;
      let matchedEntry = null;

      for (let c = 0; c < candidates.length; c++) {
        const candPath = candidates[c];
        const entry = tree.get(candPath);
        if (entry === undefined) {
          continue;
        }
        if (c === 0 && ignoreDirAtExact && isValidTreeDir(entry)) {
          continue;
        }
        hitCount++;
        if (hitCount > 1) {
          break;
        }
        matchedPath = candPath;
        matchedEntry = entry;
      }

      if (hitCount !== 1) {
        skipped++;
        continue;
      }

      const targetSegs = parseSafePath(matchedPath);
      if (targetSegs === null || !isValidSourceSegments(targetSegs)) {
        skipped++;
        continue;
      }

      const targetDirs = targetSegs.slice(0, -1);
      if (!samePackage(targetDirs, fromInfo.dirs, fromInfo.pkgIdx)) {
        skipped++;
        continue;
      }

      if (hasInvalidAncestor(tree, targetSegs)) {
        skipped++;
        continue;
      }

      if (!isValidBlobEntry(matchedEntry) || matchedEntry.size > MAX_FILE_SIZE) {
        skipped++;
        continue;
      }

      if (selectedSet.has(matchedPath)) {
        continue;
      }

      if (sourceCount + 1 > MAX_SOURCE_FILES || totalBytes + matchedEntry.size > MAX_TOTAL_SIZE) {
        skipped++;
        continue;
      }

      selectedSet.add(matchedPath);
      paths.push(matchedPath);
      sourceCount++;
      totalBytes += matchedEntry.size;
    }

    return { paths: paths, skipped: skipped };
  }

  globalThis.PPEdges = { select: select };
})();
