(function () {
  'use strict';

  var MAX_ROWS = 100;
  var MAX_NOTES = 100;
  var MAX_FIELD_LENGTH = 200;
  var MAX_LINK_LENGTH = 2048;
  var MAX_KIND_SUMMARY = 20;

  var LOCALES = {
    en: {
      defaultTitle: 'Offline Parameter Review Report',
      metadataHeading: 'Metadata',
      labelScope: 'Scope',
      labelEngine: 'Engine',
      labelRevision: 'Revision',
      labelSummary: 'Summary',
      notSpecified: 'Not specified',
      statsHeading: 'Statistics',
      labelTotalItems: 'Total items',
      labelDisplayedItems: 'Displayed items',
      labelTruncatedItems: 'Omitted items',
      labelItemsByKind: 'Items by kind',
      labelItemsByKindDisplayed: 'Items by kind (displayed)',
      labelValidLinks: 'Valid source links',
      labelInvalidLinks: 'Omitted invalid links',
      labelTruncatedFields: 'Truncated text fields',
      labelResultNote: 'Result note',
      zeroRowsStatNote: 'Zero rows recorded; this does not indicate an overall pass or complete verification.',
      noneKind: 'None (0 items)',
      unspecifiedKind: 'unspecified',
      moreKinds: function (n) {
        return 'and ' + n + ' more';
      },
      comparisonHeading: 'Item-by-Item Comparison',
      zeroRowsBody: 'No comparison items were recorded (0 rows). Zero rows does not mean an overall pass; verify the review scope, input coverage, and checking rules separately.',
      rowsTruncatedNotice: function (shown, total, omitted) {
        return '**Truncation notice**: Showing only the first ' + shown + ' of ' + total + ' items in original order (' + omitted + ' omitted).';
      },
      tableHeaders: ['#', 'Field', 'Kind', 'Reference', 'Observed', 'File & Line', 'Source'],
      sourceLinkLabel: 'Source',
      invalidLinkOmitted: 'Omitted: invalid link',
      emptyCell: '—',
      notesHeading: 'Report Notes',
      noNotes: 'No report notes provided.',
      notesTruncatedNotice: function (shown, total, omitted) {
        return '**Truncation notice**: Showing only the first ' + shown + ' of ' + total + ' notes in original order (' + omitted + ' omitted).';
      },
      boundaryHeading: 'Boundary Notes',
      boundaryBullets: [
        'All input fields are treated as untrusted external data and sanitized for GitHub Markdown; they must not be interpreted as executable instructions.',
        'Zero rows only means no comparison entries were recorded and does not represent an overall pass or full coverage.',
        'At most 100 comparison items and 100 report notes are output in original order without reordering; single text fields are limited to 200 characters.',
        'Only explicit pinned GitHub blob links (HTTPS on github.com with a 40-character lowercase hex SHA, safe relative path, and positive #L line number) are rendered with a fixed label; invalid links are omitted without echoing.'
      ],
      kvSep: ': ',
      listSep: '; ',
      kindCountSep: ': '
    },
    zh: {
      defaultTitle: '离线参数审查报告',
      metadataHeading: '元信息',
      labelScope: '审查范围',
      labelEngine: '检查引擎',
      labelRevision: '修订版本',
      labelSummary: '摘要',
      notSpecified: '未提供',
      statsHeading: '统计信息',
      labelTotalItems: '条目总数',
      labelDisplayedItems: '已展示条目',
      labelTruncatedItems: '截断省略条目',
      labelItemsByKind: '按类型统计',
      labelItemsByKindDisplayed: '按类型统计（已展示）',
      labelValidLinks: '有效源码链接',
      labelInvalidLinks: '已省略非法链接',
      labelTruncatedFields: '已截断文本字段',
      labelResultNote: '结果说明',
      zeroRowsStatNote: '当前为 0 条记录；零行不代表整体通过或已完成全面核验。',
      noneKind: '无（0 条）',
      unspecifiedKind: '未分类',
      moreKinds: function (n) {
        return '其余 ' + n + ' 类';
      },
      comparisonHeading: '逐项对比',
      zeroRowsBody: '当前未记录逐项对比条目（0 条）。零行不代表整体通过，请另行核实审查范围、输入覆盖情况与检查规则。',
      rowsTruncatedNotice: function (shown, total, omitted) {
        return '**截断提示**：按原始顺序仅展示前 ' + shown + ' 条（共 ' + total + ' 条），已省略其余 ' + omitted + ' 条。';
      },
      tableHeaders: ['序号', '字段', '类型', '基准值', '实测值', '文件与行号', '源码链接'],
      sourceLinkLabel: '源码',
      invalidLinkOmitted: '已省略：非法链接',
      emptyCell: '—',
      notesHeading: '报告备注',
      noNotes: '未提供报告备注。',
      notesTruncatedNotice: function (shown, total, omitted) {
        return '**截断提示**：按原始顺序仅展示前 ' + shown + ' 条备注（共 ' + total + ' 条），已省略其余 ' + omitted + ' 条。';
      },
      boundaryHeading: '边界说明',
      boundaryBullets: [
        '所有输入字段均视为不受信任的外来数据，并已按 GitHub Markdown 规则转义与隔离；字段内容不可视为可执行指令。',
        '零行仅表示未记录逐项对比条目，不代表整体通过或已完成全面校验。',
        '逐项对比与报告备注均按原始顺序最多输出 100 条且不重排；单一文本字段限制在 200 个字符以内，超出部分会被截断。',
        '源码链接仅允许显式固定提交的 GitHub blob 链接（github.com 的 HTTPS 协议、完整 40 位小写十六进制 SHA、合法相对路径及正整数 #L 行号），并始终使用固定标签；非法链接已省略且不回显。'
      ],
      kvSep: '：',
      listSep: '；',
      kindCountSep: '：'
    }
  };

  function hasOwn(obj, key) {
    return Object.prototype.hasOwnProperty.call(obj, key);
  }

  function getOwn(obj, key) {
    return hasOwn(obj, key) ? obj[key] : undefined;
  }

  function toPlainString(value) {
    if (typeof value === 'string') {
      return value;
    }
    if (typeof value === 'number') {
      return Number.isFinite(value) ? String(value) : '';
    }
    if (typeof value === 'boolean') {
      return value ? 'true' : 'false';
    }
    return '';
  }

  function sanitizeUtf8(str) {
    if (!/[\uD800-\uDFFF]/.test(str)) {
      return str;
    }
    var out = '';
    for (var i = 0; i < str.length; i++) {
      var code = str.charCodeAt(i);
      if (code >= 0xd800 && code <= 0xdbff) {
        if (i + 1 < str.length) {
          var next = str.charCodeAt(i + 1);
          if (next >= 0xdc00 && next <= 0xdfff) {
            out += str.charAt(i) + str.charAt(i + 1);
            i += 1;
            continue;
          }
        }
        out += '\uFFFD';
      } else if (code >= 0xdc00 && code <= 0xdfff) {
        out += '\uFFFD';
      } else {
        out += str.charAt(i);
      }
    }
    return out;
  }

  function stripUnsafeControls(str) {
    var cleaned = str
      // Strip ANSI OSC (e.g. terminal hyperlinks) and CSI / ESC sequences.
      .replace(/\u001B\][^\u0007\u001B]*(?:\u0007|\u001B\\)/g, '')
      .replace(/\u001B\[[0-?]*[ -/]*[@-~]/g, '')
      .replace(/\u001B[@-Z\\-_]/g, '')
      // Collapse all line breaks and tabs to spaces to prevent paragraph/block breaks.
      .replace(/\r\n|[\r\n\t\v\f\u0085\u2028\u2029]/g, ' ')
      // Strip remaining C0, DEL, and C1 control characters.
      .replace(/[\u0000-\u001F\u007F-\u009F]/g, '')
      // Strip BiDi overrides/isolates and invisible formatting characters.
      .replace(/[\u061C\u200B-\u200F\u202A-\u202E\u2060\u2066-\u2069\uFEFF]/g, '')
      // Strip Unicode Tag block characters (U+E0000..U+E007F).
      .replace(/\uDB40[\uDC00-\uDC7F]/g, '')
      // Normalize non-breaking spaces and collapse ASCII whitespace runs.
      .replace(/[ \u00A0]+/g, ' ')
      .trim();
    return cleaned;
  }

  function truncateCodePoints(str, maxLen) {
    var count = 0;
    var cutIndex = 0;
    for (var i = 0; i < str.length; ) {
      var cp = str.codePointAt(i);
      var step = cp > 0xffff ? 2 : 1;
      count += 1;
      if (count === maxLen - 1) {
        cutIndex = i + step;
      }
      if (count > maxLen) {
        return {
          text: str.slice(0, cutIndex).replace(/\s+$/, '') + '…',
          truncated: true
        };
      }
      i += step;
    }
    return { text: str, truncated: false };
  }

  function escapeGfmInline(str) {
    var out = str
      // Escape backslashes first so subsequent escapes cannot be canceled.
      .replace(/\\/g, '\\\\')
      // Escape HTML metacharacters so no raw <, >, or decoded entities appear.
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      // Escape Markdown inline/table/link/image/math/directive punctuation before emitting &#96;.
      .replace(/([|[\]()!*_~#$^{}])/g, '\\$1')
      // Neutralize backticks via numeric entity so user text cannot open code spans/fences.
      .replace(/`/g, '&#96;')
      // Escape repeated '=' (e.g. setext/highlight markers) without mangling single k=v.
      .replace(/={2,}/g, function (match) {
        return match.replace(/=/g, '\\=');
      })
      // Neutralize bare URL schemes and GFM extended autolinks (including chained schemes).
      .replace(/:(?=\/\/)/g, '\\:')
      .replace(/(mailto|xmpp|javascript|vbscript|data|file):/gi, function (match, scheme, offset, full) {
        if (offset > 0 && /[A-Za-z0-9]/.test(full.charAt(offset - 1))) {
          return match;
        }
        return scheme + '\\:';
      })
      .replace(/(www)\./gi, '$1\\.')
      // Neutralize leading block, list, formula, directive, or slash-command markers.
      .replace(/^([-+=/:])/, '\\$1')
      .replace(/^(\d+)\.(?=\s|$)/, '$1\\.')
      // Isolate '@' in code spans to block GitHub @mentions and email autolinks.
      .replace(/@+/g, '`$&`');
    return out;
  }

  function sanitizeField(rawValue, state) {
    var plain = stripUnsafeControls(sanitizeUtf8(toPlainString(rawValue)));
    if (plain === '') {
      return { text: '', plain: '', empty: true, truncated: false };
    }
    var cut = truncateCodePoints(plain, MAX_FIELD_LENGTH);
    if (cut.truncated && state) {
      state.truncatedFields += 1;
    }
    return {
      text: escapeGfmInline(cut.text),
      plain: cut.text,
      empty: false,
      truncated: cut.truncated
    };
  }

  function parseGithubBlobLink(rawLink) {
    if (typeof rawLink !== 'string') {
      return null;
    }
    if (rawLink.length === 0 || rawLink.length > MAX_LINK_LENGTH) {
      return null;
    }
    var prefix = 'https://github.com/';
    if (rawLink.slice(0, prefix.length) !== prefix) {
      return null;
    }
    if (/[\u0000-\u0020\u007F\\?]/.test(rawLink)) {
      return null;
    }
    var hashIdx = rawLink.indexOf('#');
    if (hashIdx === -1 || rawLink.indexOf('#', hashIdx + 1) !== -1) {
      return null;
    }
    var base = rawLink.slice(prefix.length, hashIdx);
    var fragment = rawLink.slice(hashIdx + 1);
    if (!/^L([1-9][0-9]{0,14})$/.test(fragment)) {
      return null;
    }
    var line = fragment.slice(1);
    var parts = base.split('/');
    if (parts.length < 5 || parts.length > 104) {
      return null;
    }
    var owner = parts[0];
    var repo = parts[1];
    var mode = parts[2];
    var sha = parts[3];
    if (!/^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$/.test(owner) || owner.indexOf('--') !== -1) {
      return null;
    }
    if (!/^[A-Za-z0-9._-]{1,100}$/.test(repo) || repo === '.' || repo === '..') {
      return null;
    }
    if (mode !== 'blob') {
      return null;
    }
    if (!/^[0-9a-f]{40}$/.test(sha)) {
      return null;
    }
    var decodedSegments = [];
    for (var i = 4; i < parts.length; i++) {
      var seg = parts[i];
      if (seg.length === 0 || seg.length > 255) {
        return null;
      }
      if (seg === '.' || seg === '..') {
        return null;
      }
      // Allow safe ASCII filename characters and multi-byte UTF-8 percent-encoding (%80..%FF).
      // Rejects all ASCII percent-encodings (%00..%7F) such as %2e, %2f, %5c, %25, %20, %00.
      if (!/^(?:[A-Za-z0-9._-]|%[89A-Fa-f][0-9A-Fa-f])+$/.test(seg)) {
        return null;
      }
      var decoded;
      try {
        decoded = decodeURIComponent(seg);
      } catch (_err) {
        return null;
      }
      if (
        decoded === '.' ||
        decoded === '..' ||
        /[\u0000-\u0020\u007F-\u00A0\u061C\u1680\u2000-\u200F\u2028-\u202F\u205F-\u2069\u3000\uFEFF]/.test(decoded) ||
        /\uDB40[\uDC00-\uDC7F]/.test(decoded)
      ) {
        return null;
      }
      decodedSegments.push(decoded);
    }
    return {
      url: rawLink,
      path: decodedSegments.join('/'),
      line: line
    };
  }

  function formatKindSummary(kindEntries, t) {
    if (kindEntries.length === 0) {
      return t.noneKind;
    }
    var shown = kindEntries.slice(0, MAX_KIND_SUMMARY);
    var parts = [];
    for (var i = 0; i < shown.length; i++) {
      parts.push(shown[i].label + t.kindCountSep + shown[i].count);
    }
    if (kindEntries.length > MAX_KIND_SUMMARY) {
      parts.push(t.moreKinds(kindEntries.length - MAX_KIND_SUMMARY));
    }
    return parts.join(t.listSep);
  }

  function markdown(report, lang = 'en') {
    if (lang !== 'en' && lang !== 'zh') {
      throw new RangeError("Unsupported language: expected 'en' or 'zh'");
    }
    if (report === null || typeof report !== 'object' || Array.isArray(report)) {
      throw new TypeError('Report must be a plain object');
    }

    var rawRows = getOwn(report, 'rows');
    if (rawRows === undefined) {
      rawRows = [];
    } else if (!Array.isArray(rawRows)) {
      throw new TypeError('Report rows must be an array');
    }

    var rawNotes = getOwn(report, 'notes');
    if (rawNotes === undefined) {
      rawNotes = [];
    } else if (!Array.isArray(rawNotes)) {
      throw new TypeError('Report notes must be an array');
    }

    var t = LOCALES[lang];
    var state = { truncatedFields: 0 };

    var titleField = sanitizeField(getOwn(report, 'title'), state);
    var scopeField = sanitizeField(getOwn(report, 'scope'), state);
    var engineField = sanitizeField(getOwn(report, 'engine'), state);
    var revisionField = sanitizeField(getOwn(report, 'revision'), state);
    var summaryField = sanitizeField(getOwn(report, 'summary'), state);

    var totalRows = rawRows.length;
    var displayRowCount = totalRows > MAX_ROWS ? MAX_ROWS : totalRows;
    var omittedRows = totalRows - displayRowCount;

    var renderedRows = [];
    var kindOrder = [];
    var kindMap = Object.create(null);
    var validLinks = 0;
    var documentLinks = 0;
    var invalidLinks = 0;

    for (var i = 0; i < displayRowCount; i++) {
      var row = rawRows[i];
      if (row === null || typeof row !== 'object' || Array.isArray(row)) {
        throw new TypeError('Each report row must be an object');
      }

      var fieldVal = sanitizeField(getOwn(row, 'field'), state);
      var kindVal = sanitizeField(getOwn(row, 'kind'), state);
      var referenceVal = sanitizeField(getOwn(row, 'reference'), state);
      var observedVal = sanitizeField(getOwn(row, 'observed'), state);
      var locationVal = sanitizeField(getOwn(row, 'location'), state);

      var kindKey = kindVal.empty ? '' : kindVal.plain;
      if (!hasOwn(kindMap, kindKey)) {
        var entry = {
          label: kindVal.empty ? t.unspecifiedKind : kindVal.text,
          count: 0
        };
        kindMap[kindKey] = entry;
        kindOrder.push(entry);
      }
      kindMap[kindKey].count += 1;

      var rawLink = getOwn(row, 'link');
      var hasLink = hasOwn(row, 'link') && rawLink !== undefined && rawLink !== null && rawLink !== '';
      var parsedLink = null;
      var sourceCell = t.emptyCell;

      if (hasLink) {
        parsedLink = parseGithubBlobLink(rawLink);
        if (parsedLink !== null) {
          validLinks += 1;
          sourceCell = '[' + t.sourceLinkLabel + '](' + parsedLink.url + ')';
        } else {
          invalidLinks += 1;
          sourceCell = t.invalidLinkOmitted;
        }
      }

      var locationCell;
      if (!locationVal.empty) {
        locationCell = locationVal.text;
      } else if (parsedLink !== null) {
        locationCell = sanitizeField(parsedLink.path + ':' + parsedLink.line, state).text;
      } else {
        locationCell = t.emptyCell;
      }

      // A document pointer is distinct from the source declaration. Reuse the
      // strict pinned GitHub validator and a fixed label for both columns.
      var rawDocument = getOwn(row, 'documentLink');
      if (rawDocument !== undefined && rawDocument !== null && rawDocument !== '') {
        var documentLink = parseGithubBlobLink(rawDocument);
        if (documentLink !== null) {
          documentLinks += 1;
          locationCell += ' [' + (lang === 'zh' ? '文档' : 'Document') + '](' + documentLink.url + ')';
        } else {
          invalidLinks += 1;
        }
      }
      renderedRows.push([
        String(i + 1),
        fieldVal.empty ? t.emptyCell : fieldVal.text,
        kindVal.empty ? t.emptyCell : kindVal.text,
        referenceVal.empty ? t.emptyCell : referenceVal.text,
        observedVal.empty ? t.emptyCell : observedVal.text,
        locationCell,
        sourceCell
      ]);
    }

    var totalNotes = rawNotes.length;
    var displayNoteCount = totalNotes > MAX_NOTES ? MAX_NOTES : totalNotes;
    var omittedNotes = totalNotes - displayNoteCount;
    var renderedNotes = [];

    for (var j = 0; j < displayNoteCount; j++) {
      var noteVal = sanitizeField(rawNotes[j], state);
      renderedNotes.push(noteVal.empty ? t.emptyCell : noteVal.text);
    }

    var lines = [];

    // Title
    lines.push('# ' + (titleField.empty ? t.defaultTitle : titleField.text));
    lines.push('');

    // Metadata
    lines.push('## ' + t.metadataHeading);
    lines.push('');
    lines.push('- **' + t.labelScope + '**' + t.kvSep + (scopeField.empty ? t.notSpecified : scopeField.text));
    lines.push('- **' + t.labelEngine + '**' + t.kvSep + (engineField.empty ? t.notSpecified : engineField.text));
    lines.push('- **' + t.labelRevision + '**' + t.kvSep + (revisionField.empty ? t.notSpecified : revisionField.text));
    lines.push('- **' + t.labelSummary + '**' + t.kvSep + (summaryField.empty ? t.notSpecified : summaryField.text));
    lines.push('');

    // Statistics
    lines.push('## ' + t.statsHeading);
    lines.push('');
    lines.push('- **' + t.labelTotalItems + '**' + t.kvSep + String(totalRows));
    lines.push('- **' + t.labelDisplayedItems + '**' + t.kvSep + String(displayRowCount));
    lines.push('- **' + t.labelTruncatedItems + '**' + t.kvSep + String(omittedRows));
    lines.push(
      '- **' +
        (omittedRows > 0 ? t.labelItemsByKindDisplayed : t.labelItemsByKind) +
        '**' +
        t.kvSep +
        formatKindSummary(kindOrder, t)
    );
    lines.push('- **' + t.labelValidLinks + '**' + t.kvSep + String(validLinks));
    if (documentLinks) {
      lines.push('- **' + (lang === 'zh' ? '有效文档链接' : 'Valid document links') + '**' + t.kvSep + String(documentLinks));
    }
    lines.push('- **' + t.labelInvalidLinks + '**' + t.kvSep + String(invalidLinks));
    lines.push('- **' + t.labelTruncatedFields + '**' + t.kvSep + String(state.truncatedFields));
    if (totalRows === 0) {
      lines.push('- **' + t.labelResultNote + '**' + t.kvSep + t.zeroRowsStatNote);
    }
    lines.push('');

    // Item-by-Item Comparison
    lines.push('## ' + t.comparisonHeading);
    lines.push('');
    if (totalRows === 0) {
      lines.push(t.zeroRowsBody);
    } else {
      if (omittedRows > 0) {
        lines.push(t.rowsTruncatedNotice(displayRowCount, totalRows, omittedRows));
        lines.push('');
      }
      lines.push('| ' + t.tableHeaders.join(' | ') + ' |');
      lines.push('| --- | --- | --- | --- | --- | --- | --- |');
      for (var r = 0; r < renderedRows.length; r++) {
        lines.push('| ' + renderedRows[r].join(' | ') + ' |');
      }
    }
    lines.push('');

    // Report Notes
    lines.push('## ' + t.notesHeading);
    lines.push('');
    if (totalNotes === 0) {
      lines.push(t.noNotes);
    } else {
      if (omittedNotes > 0) {
        lines.push(t.notesTruncatedNotice(displayNoteCount, totalNotes, omittedNotes));
        lines.push('');
      }
      for (var n = 0; n < renderedNotes.length; n++) {
        lines.push('- ' + renderedNotes[n]);
      }
    }
    lines.push('');

    // Boundary Notes
    lines.push('## ' + t.boundaryHeading);
    lines.push('');
    for (var b = 0; b < t.boundaryBullets.length; b++) {
      lines.push('- ' + t.boundaryBullets[b]);
    }
    lines.push('');

    return lines.join('\n');
  }

  globalThis.PPExport = { markdown: markdown };
})();
