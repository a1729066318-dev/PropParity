// PropParity local preview. Input is data only. No imports, evaluation or I/O.
(() => {
  'use strict';

  const identifier = value => typeof value === 'string' && /^[A-Za-z_$][\w$]*$/.test(value);
  const normalize = s => typeof s === 'string' ? s.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n') : '';
  const component = name => name.replace(/Props$/, '');

  // Collapse balanced groups so an inner tuple, object or call cannot create an
  // extra property or parameter. Reject unknown lexical contexts conservatively.
  function tokenize(text, source) {
    const root = [], stack = [], pairs = new Map([['(', ')'], ['[', ']'], ['{', '}']]);
    const token = /[\w$]+|=>|\S/gy;
    let out = root, line = 1;
    for (let i = 0; i < text.length;) {
      const c = text[i], next = text[i + 1];
      if (/\s/.test(c)) {
        if (c === '\n') line++;
        i++;
        continue;
      }
      if (c === '/' && next === '/') {
        if (!source) return null;
        i = text.indexOf('\n', i + 2);
        if (i < 0) break;
        continue;
      }
      if (c === '/' && next === '*') {
        if (!source) return null;
        const end = text.indexOf('*/', i + 2);
        if (end < 0) return null;
        while (i < end + 2) if (text[i++] === '\n') line++;
        continue;
      }
      if (c === '/' && text[i - 1] !== '<' && next !== '>') return null;
      if (c === '"' || c === "'" || c === '`') {
        const start = i++;
        out.push({ v: c, line });
        while (i < text.length && text[i] !== c) {
          if (c === '`' && text.startsWith('${', i)) return null;
          if (text[i] === '\\') i++;
          if (text[i++] === '\n') line++;
        }
        if (i >= text.length) return null;
        out[out.length - 1].v = text.slice(start, ++i);
        continue;
      }
      token.lastIndex = i;
      const v = token.exec(text)[0];
      i = token.lastIndex;
      if (pairs.has(v)) {
        const body = [];
        out.push({ v, line, body });
        stack.push({ out, end: pairs.get(v) });
        out = body;
      } else if (')]}'.includes(v)) {
        const parent = stack.pop();
        if (!parent || parent.end !== v) return null;
        out = parent.out;
      } else out.push({ v, line });
    }
    return stack.length ? null : root;
  }

  function key(token) {
    const raw = token?.v;
    if (identifier(raw)) return raw;
    const literal = raw === '[' && token.body.length === 1 ? token.body[0].v : raw;
    return /^(['"`])([A-Za-z_$][\w$]*)\1$/.exec(literal)?.[2];
  }

  // Parse just the direct property syntax, never a method, call site or alias.
  function property(parts, start) {
    let i = start;
    if (parts[i]?.v === 'readonly' && key(parts[i + 1])) i++;
    const line = parts[i]?.line, field = key(parts[i++]);
    if (!field) return null;
    if (parts[i]?.v === '?') i++;
    if (parts[i]?.v === '(' || parts[i]?.v === '<') return { field, method: true };
    if (parts[i]?.v !== ':') return null;
    return { field, line, value: i + 1 };
  }

  // Angle brackets belong to generic types here. Newline-separated members
  // are accepted only when the next property has a recognizable declaration.
  function split(parts, members) {
    const entries = [];
    let start = 0, angles = 0;
    for (let i = 0; i < parts.length; i++) {
      const { v, line } = parts[i];
      if (v === '<') angles++;
      if (v === '>' && --angles < 0) return null;
      if (angles) continue;
      if (v === ',' || (members && v === ';')) {
        if (!members && i === start) return null;
        if (i > start) entries.push(parts.slice(start, i));
        start = i + 1;
      } else if (members && i > start && line > parts[i - 1].line &&
                 parts[i - 1].v !== 'readonly' && property(parts, i)) {
        entries.push(parts.slice(start, i));
        start = i;
      }
    }
    if (angles) return null;
    if (start < parts.length) entries.push(parts.slice(start));
    return entries;
  }

  function simpleResult(parts) {
    let angles = 0, needsName = true;
    for (const { v, body } of parts) {
      if (needsName) {
        if (!identifier(v)) return false;
        needsName = false;
      } else if (v === '<') { angles++; needsName = true; }
      else if (v === '>' && angles) angles--;
      else if (v === '.' || (v === ',' && angles)) needsName = true;
      else if (v !== '[' || body.length) return false;
    }
    return !needsName && angles === 0;
  }

  function parameters(signature, typed) {
    if (!signature || signature[0]?.v !== '(' || signature[1]?.v !== '=>') return null;
    if (!simpleResult(signature.slice(2))) return null;
    const args = split(signature[0].body, false);
    if (!args || args.length < 2) return null;
    const names = [];
    for (const arg of args) {
      const name = arg[0].v;
      if (!identifier(name) || /^(?:this|_+)$/.test(name)) return null;
      const colon = arg[1]?.v === '?' ? 2 : 1;
      if (arg.length > colon || typed) {
        if (arg[colon]?.v !== ':' || !arg[colon + 1]) return null;
        if (arg.some(t => ['=', ';'].includes(t.v))) return null;
      }
      names.push(name);
    }
    return new Set(names).size === names.length ? names : null;
  }

  // Duplicate names invalidate the field even if one occurrence is unsupported.
  function add(index, field, owner, line, value, typed) {
    if (value?.some(t => t.v === '=>')) index.candidates.add(field);
    const params = parameters(value, typed);
    index.fields.set(field, params && !index.fields.has(field) ? { owner, line, params } : null);
  }

  function declaration(tokens, start) {
    const kind = tokens[start].v, name = tokens[start + 1]?.v;
    if (!['interface', 'type'].includes(kind) || !identifier(name)) return null;
    let i = start + 2, depth = 0;
    if (tokens[i]?.v === '<') {
      do {
        const v = tokens[i++].v;
        if (v === '<') depth++;
        if (v === '>') depth--;
        if ([';', 'interface', 'type'].includes(v)) return null;
      } while (depth && i < tokens.length);
    }
    if (kind === 'type') {
      if (tokens[i++]?.v !== '=' || ['&', '|', '['].includes(tokens[i + 1]?.v)) return null;
    } else if (tokens[i]?.v === 'extends') {
      while (++i < tokens.length) {
        const v = tokens[i].v;
        if (v === '{' && !depth) break;
        if (v === '<') depth++;
        if (v === '>') depth--;
        if (depth < 0 || [';', 'interface', 'type'].includes(v)) return null;
      }
    }
    if (depth || tokens[i]?.v !== '{') return null;
    return { owner: component(name), body: tokens[i].body, end: i };
  }

  function parseSource(text, candidates) {
    const tokens = tokenize(text, true) || [];
    const index = { fields: new Map(), candidates, scopes: 0 };
    for (let i = 0; i < tokens.length; i++) {
      const decl = declaration(tokens, i);
      if (!decl) continue;
      i = decl.end;
      const members = split(decl.body, true);
      if (!members) continue;
      index.scopes++;
      for (const member of members) {
        const prop = property(member, 0);
        if (!prop) continue;
        const value = prop.method ? null : member.slice(prop.value);
        add(index, prop.field, decl.owner, prop.line, value, true);
      }
    }
    return index;
  }

  // Each GFM row stays on its physical line. Only escaped pipes are cell data.
  function cells(line) {
    if (!line.includes('|') || /^(?: {4}| {0,3}[>\t])/.test(line)) return [];
    const parts = [];
    let value = '';
    for (let i = 0; i < line.length; i++) {
      const c = line[i];
      if (c === '\\' && (line[i + 1] === '|' || line[i + 1] === '\\')) value += line[++i];
      else if (c === '|') { parts.push(value.trim()); value = ''; }
      else value += c;
    }
    if (!parts[0]) parts.shift();
    if (value.trim()) parts.push(value.trim());
    return parts;
  }

  function tableHeader(head, rule) {
    if (head.length < 2 || head.length !== rule.length || !rule.every(s => /^:?-+:?$/.test(s))) return null;
    const names = [], types = [];
    head.forEach((s, i) => {
      s = s.replace(/[`*\s]/g, '').toLowerCase();
      if (/^(?:property|properties|prop|props|name|parameter|参数(?:名|名称)?|属性(?:名|名称)?|名称)$/.test(s)) names.push(i);
      if (/^(?:type|类型)(?:[(（](?:default(?:value)?|默认值)[)）])?$/.test(s)) types.push(i);
    });
    return names.length === 1 && types.length === 1 ? { name: names[0], type: types[0], size: head.length } : null;
  }

  function heading(raw) {
    const title = raw.replace(/[`*]/g, '').replace(/\s+#+\s*$/, '').trim();
    if (/\b(?:examples?|demos?|usage|tutorial|playground)\b|示例|演示|用法|例子|样例/i.test(title)) return false;
    if (/^(?:api|props?|properties|parameters?|attributes?|属性|参数|接口|组件属性)(?:\s+API)?$/i.test(title)) return '';
    const tag = /^<([A-Z][\w$.]*)\s*\/?>(?:\s+(?:Props|API|Properties|[\u3400-\u9fff]+))?$/.exec(title);
    const name = tag || /^([A-Z][\w$.]*)(?:\s+(?:Props|API|Properties|[\u3400-\u9fff]+))?$/.exec(title);
    return name ? component(name[1]) : false;
  }

  function parseDocs(text, candidates) {
    const index = { fields: new Map(), candidates, scopes: 0 };
    const lines = text.split('\n'), sections = [];
    let fence, hidden, table;
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (fence) {
        const close = /^ {0,3}(`+|~+)\s*$/.exec(line);
        if (close && close[1][0] === fence[0] && close[1].length >= fence.length) fence = null;
        continue;
      }
      if (hidden) {
        if (line.toLowerCase().includes(hidden)) hidden = null;
        continue;
      }
      const open = /^ {0,3}(?:(?:[-+*]|\d{1,9}[.)])\s+)?(`{3,}|~{3,})/.exec(line);
      if (open) { fence = open[1]; table = null; continue; }
      const html = /^\s*<(pre|code|script|style|textarea|details|div|table)\b/i.exec(line);
      if (html || line.includes('<!--')) {
        const end = html ? '</' + html[1].toLowerCase() + '>' : '-->';
        if (!line.toLowerCase().includes(end)) hidden = end;
        table = null;
        continue;
      }
      const title = /^ {0,3}(#{1,6})\s+(.+)/.exec(line);
      const underline = !title && line.trim() && /^ {0,3}(=+|-+)\s*$/.exec(lines[i + 1] || '');
      if (title || underline) {
        sections.length = title ? title[1].length - 1 : Number(underline[1][0] === '-');
        sections.push(heading(title ? title[2] : line));
        if (underline) i++;
        table = null;
        continue;
      }
      if (sections.includes(false)) continue;
      const row = cells(line);
      if (!row.length) { table = null; continue; }
      if (!table) {
        table = tableHeader(row, cells(lines[i + 1] || ''));
        if (table) { index.scopes++; i++; }
        continue;
      }
      const field = row[table.name]?.replace(/^`([^`]+)`$/, '$1').replace(/\?$/, '');
      if (!identifier(field)) continue;
      const raw = (row[table.type] || '').replace(/^`([^`]+)`$/, '$1').trim();
      if (raw.includes('=>')) candidates.add(field);
      const signature = row.length === table.size && raw.startsWith('(') ? tokenize(raw, false) : null;
      const owner = sections.filter(Boolean).pop() || '';
      add(index, field, owner, i + 1, signature, false);
    }
    return index;
  }

  function check(input) {
    const candidates = new Set(), rows = [];
    const source = parseSource(normalize(input?.source), candidates);
    const en = parseDocs(normalize(input?.en), candidates);
    const zh = parseDocs(normalize(input?.zh), candidates);
    for (const field of candidates) {
      const src = source.fields.get(field), eng = en.fields.get(field), chn = zh.fields.get(field);
      if (!src || !eng || !chn) continue;
      const scopes = [src.owner, eng.owner, chn.owner];
      if (new Set(scopes.filter(Boolean)).size > 1) continue;
      if (Math.max(source.scopes, en.scopes, zh.scopes) > 1 && !scopes.every(Boolean)) continue;
      const names = new Set(src.params);
      if (![eng, chn].every(d => d.params.length === names.size && d.params.every(p => names.has(p)))) continue;
      const sides = [];
      if (eng.params.some((p, i) => p !== src.params[i])) sides.push('en');
      if (chn.params.some((p, i) => p !== src.params[i])) sides.push('zh');
      const evidence = ({ line, params }) => ({ line, params });
      rows.push({ field, source: evidence(src), en: evidence(eng), zh: evidence(chn),
                  status: sides.length ? 'mismatch' : 'match', sides });
    }
    return { rows, skipped: candidates.size - rows.length };
  }

  globalThis.PPCallbacks = Object.freeze({ check });
})();
