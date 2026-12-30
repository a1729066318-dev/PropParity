"use strict";
// Parse only text received on stdin. Never load project dependencies or configurations.
const ts = require("./vendor/typescript.js");
const readline = require("node:readline");
const named = (n) =>
  n && (ts.isIdentifier(n) || ts.isStringLiteral(n) || ts.isNumericLiteral(n))
    ? n.text
    : "";
const codeExt = {
  ts: ts.ScriptKind.TS,
  tsx: ts.ScriptKind.TSX,
  js: ts.ScriptKind.JSX,
  jsx: ts.ScriptKind.JSX,
};
function parse(path, text, kind, offset, out, setup = false) {
  const source = ts.createSourceFile(
    path,
    text,
    ts.ScriptTarget.Latest,
    true,
    kind,
  );
  const line = (n) =>
    offset + source.getLineAndCharacterOfPosition(n.getStart(source)).line + 1;
  if (source.parseDiagnostics.length) {
    out.errors.push({
      line: line(source) + 0,
      count: source.parseDiagnostics.length,
    });
    return;
  }
  const unwrap = (x) => {
    while (
      x &&
      (ts.isParenthesizedExpression(x) ||
        ts.isParenthesizedTypeNode(x) ||
        ts.isAsExpression(x) ||
        ts.isSatisfiesExpression(x) ||
        ts.isNonNullExpression(x) ||
        ts.isTypeAssertionExpression(x))
    )
      x = x.expression || x.type;
    return x;
  };
  // Keep exact literal spellings. A template string, identifier, or expression
  // must never be evaluated or turned into a value by stripping punctuation.
  function literal(raw) {
    const v = unwrap(raw);
    if (!v) return;
    if (
      v.kind === ts.SyntaxKind.TrueKeyword ||
      v.kind === ts.SyntaxKind.FalseKeyword ||
      ts.isNumericLiteral(v) ||
      (ts.isPrefixUnaryExpression(v) &&
        v.operator === ts.SyntaxKind.MinusToken &&
        ts.isNumericLiteral(v.operand))
    )
      return [line(v), v.getText(source)];
  }
  function cleanObject(v) {
    if (!v || !ts.isObjectLiteralExpression(v)) return false;
    const names = v.properties.map((m) => named(m.name));
    return names.every(Boolean) && new Set(names).size === names.length;
  }
  // Keep evidence about different roles separate from declared props. It
  // must never raise a match score or certify a missing translation.
  const numberProps = new Map();
  function slotRoles(component, call) {
    const opts = call.arguments[0];
    if (!cleanObject(opts) || !out.imports.some(([k, lib, original]) =>
      k === "defineComponent" && lib === "vue" && original === k))
      return;
    const get = (key) => opts.properties.find((p) => named(p.name) === key)?.initializer;
    const props = get("props"), slots = get("slots");
    if (!props || !ts.isCallExpression(props) || named(props.expression) !== "initDefaultProps"
        || !out.imports.some(([k]) => k === "initDefaultProps")
        || !slots || !ts.isAsExpression(slots) || !ts.isIdentifier(slots.expression)
        || named(slots.expression) !== "Object"
        || !ts.isTypeReferenceNode(slots.type)
        || !["CustomSlotsType", "SlotsType"].includes(named(slots.type.typeName))) return;
    const factory = props.arguments[0], shape = slots.type.typeArguments?.[0];
    if (!factory || !ts.isCallExpression(factory) || factory.arguments.length
        || !shape || !ts.isTypeLiteralNode(shape)) return;
    const id = named(factory.expression);
    if (id !== component[0].toLowerCase() + component.slice(1) + "Props") return;
    const keys = shape.members.map((m) => ts.isPropertySignature(m) && named(m.name));
    if (!keys.every(Boolean) || new Set(keys).size !== keys.length) return;
    const targets = numberProps.get(id);
    if (targets?.length)
      out.roles.push([id, "slot", targets, shape.members.map((m) => [named(m.name), line(m)])]);
  }
  function vueDefault(m) {
    if (!ts.isPropertyAssignment(m)) return;
    const opts = unwrap(m.initializer);
    if (!cleanObject(opts)) return;
    const get = (key) => opts.properties.find((p) => named(p.name) === key);
    const type = unwrap(get("type")?.initializer);
    const result = literal(get("default")?.initializer);
    if (!type || !result || !ts.isIdentifier(type)) return;
    const boolean = ["true", "false"].includes(result[1]);
    if (type.text === (boolean ? "Boolean" : "Number")) return result;
  }
  // Compiler macros are only meaningful in a single unambiguous SFC setup
  // block. Do not follow imported/shared props or guess at shadowed names.
  const uses = setup ? new Map() : null;
  let defaultsCall;
  function setupDefaults() {
    const call = defaultsCall;
    if (
      uses.get("withDefaults") !== 1 ||
      uses.get("defineProps") !== 1 ||
      // Model macros can also contribute props and their own defaults.
      uses.has("defineModel") ||
      !ts.isCallExpression(call) ||
      !ts.isIdentifier(call.expression) ||
      call.expression.text !== "withDefaults" ||
      call.questionDotToken ||
      call.typeArguments ||
      call.arguments.length !== 2
    )
      return;
    const parent = call.parent;
    if (ts.isVariableDeclaration(parent)) {
      const list = parent.parent;
      if (
        !ts.isIdentifier(parent.name) ||
        !(list.flags & ts.NodeFlags.Const) ||
        list.declarations.length !== 1 ||
        !ts.isVariableStatement(list.parent) ||
        list.parent.modifiers ||
        list.parent.parent !== source
      )
        return;
    } else if (!ts.isExpressionStatement(parent) || parent.parent !== source)
      return;
    const [props, config] = call.arguments;
    if (
      !ts.isCallExpression(props) ||
      !ts.isIdentifier(props.expression) ||
      props.expression.text !== "defineProps" ||
      props.questionDotToken ||
      props.arguments.length ||
      props.typeArguments?.length !== 1 ||
      !cleanObject(config) ||
      !config.properties.every(ts.isPropertyAssignment)
    )
      return;
    const type = props.typeArguments[0];
    if (!ts.isTypeReferenceNode(type) || type.typeArguments) return;
    const name = named(type.typeName);
    if (!name || uses.get(name) !== 2) return;
    const declaration = source.statements.find(
      (s) =>
        (ts.isInterfaceDeclaration(s) || ts.isTypeAliasDeclaration(s)) &&
        s.name.text === name,
    );
    if (!declaration || declaration.typeParameters) return;
    let shape = ts.isInterfaceDeclaration(declaration)
      ? declaration
      : declaration.type;
    const partial =
      ts.isTypeReferenceNode(shape) &&
      ts.isIdentifier(shape.typeName) &&
      shape.typeName.text === "Partial";
    if (partial) {
      // Permit only [export] type Props = Partial<{ ... }> in this setup.
      // A second Partial identifier could bind or shadow the utility type.
      const mods = declaration.modifiers;
      if (
        (mods &&
          (mods.length !== 1 || mods[0].kind !== ts.SyntaxKind.ExportKeyword)) ||
        uses.get("Partial") !== 1 ||
        shape.typeArguments?.length !== 1 ||
        !ts.isTypeLiteralNode(shape.typeArguments[0])
      )
        return;
      shape = shape.typeArguments[0];
    } else if (declaration.modifiers) return;
    if (
      declaration.heritageClauses ||
      (!ts.isInterfaceDeclaration(shape) && !ts.isTypeLiteralNode(shape))
    )
      return;
    const members = new Map();
    for (const m of shape.members) {
      const key = named(m.name);
      if (
        !ts.isPropertySignature(m) ||
        // Avoid quoted aliases such as "max-size" alongside maxSize.
        !ts.isIdentifier(m.name) ||
        m.initializer ||
        !key ||
        members.has(key)
      )
        return;
      members.set(key, m.type);
    }
    const results = [];
    const numericUnions = [];
    for (const m of config.properties) {
      const key = named(m.name);
      if (!members.has(key) || key === "__proto__") return;
      const v = m.initializer;
      if (v !== unwrap(v)) continue;
      const value = literal(v);
      if (!value) continue;
      const bool = ["true", "false"].includes(value[1]);
      const kind = bool
        ? ts.SyntaxKind.BooleanKeyword
        : ts.SyntaxKind.NumberKeyword;
      const memberType = members.get(key);
      const evidence = [name, line(declaration), key, ...value];
      if (memberType?.kind === kind) results.push(evidence);
      else if (
        !bool &&
        memberType &&
        ts.isUnionTypeNode(memberType) &&
        memberType.types.length === 2 &&
        memberType.types.some((t) => t.kind === ts.SyntaxKind.NumberKeyword) &&
        memberType.types.some((t) => t.kind === ts.SyntaxKind.StringKeyword)
      )
        numericUnions.push(evidence);
    }
    // Key by the owning declaration, not just by a member's source line.
    if (results.length) out.setupDefaults = results;
    if (numericUnions.length) out.numericUnionDefaults = numericUnions;
  }
  function readBlock(id, n, label, value, heritage = []) {
    const members = [],
      deprecated = [],
      refs = [],
      skip = [];
    let ordered = false;
    // A later object spread overrides earlier keys, even on the same line.
    function reference(item) {
      if (ordered) item.after = members.length;
      refs.push(item);
    }
    function unknown(node) {
      skip.push(line(node));
      if (ordered) reference({});
    }
    function collect(raw) {
      const v = unwrap(raw);
      if (!v) return;
      if (ts.isIntersectionTypeNode(v)) {
        for (const part of v.types) collect(part);
        return;
      }
      if (ts.isTypeReferenceNode(v)) {
        const key = named(v.typeName);
        if (
          [
            "Readonly",
            "Partial",
            "Required",
            "PropsWithChildren",
            "ExtractPropTypes",
            "ExtractPublicPropTypes",
          ].includes(key)
        ) {
          collect(v.typeArguments?.[0]);
          return;
        }
        if (key === "Pick" || key === "Omit") {
          const [base, keys] = v.typeArguments || [];
          if (!base || !keys || !ts.isTypeReferenceNode(base)) {
            unknown(v);
            return;
          }
          const names = (ts.isUnionTypeNode(keys) ? keys.types : [keys]).map(
            (k) => (ts.isLiteralTypeNode(k) ? named(k.literal) : ""),
          );
          if (names.length && names.every(Boolean) && named(base.typeName))
            reference({ name: named(base.typeName), op: key, keys: names });
          else unknown(v);
          return;
        }
        if (key) reference({ name: key });
        else unknown(v);
        return;
      }
      if (ts.isTypeQueryNode(v)) {
        const k = named(v.exprName);
        if (k) reference({ name: k });
        else unknown(v);
        return;
      }
      if (ts.isIdentifier(v)) {
        reference({ name: v.text });
        return;
      }
      if (
        ts.isArrowFunction(v) ||
        ts.isFunctionDeclaration(v) ||
        ts.isFunctionExpression(v)
      ) {
        if (v.body && ts.isBlock(v.body)) {
          const ret = v.body.statements.filter(ts.isReturnStatement);
          if (ret.length === 1) collect(ret[0].expression);
        } else collect(v.body);
        return;
      }
      if (ts.isCallExpression(v)) {
        const callee = named(v.expression);
        if (
          [
            "defineProps",
            "buildProps",
            "definePropType",
            "createProps",
            "withDefaults",
            "mergeProps",
            "defineComponentProps",
          ].includes(callee)
        ) {
          if (callee === "mergeProps") {
            ordered = true;
            v.arguments.forEach(collect);
            return;
          }
          collect(v.typeArguments?.[0] || v.arguments[0]);
        } else unknown(v);
        return;
      }
      if (ts.isArrayLiteralExpression(v)) {
        for (const key of v.elements)
          if (ts.isStringLiteral(key)) members.push([key.text, line(key)]);
        return;
      }
      const list =
        ts.isInterfaceDeclaration(v) || ts.isTypeLiteralNode(v)
          ? v.members
          : ts.isObjectLiteralExpression(v)
            ? v.properties
            : null;
      if (!list) {
        unknown(v);
        return;
      }
      if (ts.isObjectLiteralExpression(v)) ordered = true;
      const directVue =
        (["vue-options", "defineProps", "props-file"].includes(label) ||
          (label === "object" && /props$/i.test(id))) &&
        cleanObject(v);
      if (directVue && label === "object" && ts.isArrowFunction(value) && !value.parameters.length)
        numberProps.set(id, list.filter((m) => ts.isPropertyAssignment(m)
          && ts.isIdentifier(m.initializer) && m.initializer.text === "Number")
          .map((m) => [named(m.name), line(m)]));
      for (const m of list) {
        if (ts.isSpreadAssignment(m)) {
          collect(m.expression);
          continue;
        }
        const key = named(m.name);
        if (key) {
          members.push([key, line(m)]);
          // Only trust a JSDoc tag bound to this member, never prose or the
          // containing declaration's tags. Keep the member for exact checks.
          if (m.jsDoc?.some((doc) => doc.tags?.some(ts.isJSDocDeprecatedTag)))
            deprecated.push(members.length - 1);
          if (directVue) {
            const value = vueDefault(m);
            if (value) out.defaults.push([key, line(m), ...value]);
          }
          if (ts.isPropertySignature(m) && m.type) {
            const type = m.type.getText(source);
            if (type.length <= 180) out.types.push([key, line(m), type]);
          }
          const sig = ts.isMethodSignature(m)
            ? m
            : m.type && ts.isFunctionTypeNode(m.type)
              ? m.type
              : null;
          if (
            sig &&
            sig.parameters.length > 1 &&
            sig.parameters.every(
              (p) => ts.isIdentifier(p.name) && !p.dotDotDotToken,
            )
          ) {
            const args = sig.parameters.map((p) => p.name.text);
            if (new Set(args).size === args.length)
              out.parameters.push([key, line(m), args]);
          }
        } else unknown(m);
      }
    }
    for (const clause of heritage)
      for (const type of clause.types) {
        const key = named(type.expression);
        if (key) refs.push({ name: key });
        else skip.push(line(type));
      }
    collect(value);
    if (id && (members.length || refs.length))
      out.blocks.push({ id, label, line: line(n), members, deprecated, refs, skip, ordered });
  }
  for (const n of source.statements) {
    if (ts.isImportDeclaration(n) && ts.isStringLiteral(n.moduleSpecifier)) {
      const spec = n.moduleSpecifier.text,
        clause = n.importClause;
      if (clause?.name) out.imports.push([clause.name.text, spec, "default"]);
      const b = clause?.namedBindings;
      if (b && ts.isNamedImports(b))
        for (const item of b.elements)
          out.imports.push([
            item.name.text,
            spec,
            named(item.propertyName) || item.name.text,
          ]);
    }
    if (ts.isInterfaceDeclaration(n))
      readBlock(n.name.text, n, "interface", n, n.heritageClauses);
    else if (ts.isTypeAliasDeclaration(n))
      readBlock(n.name.text, n, "type", n.type);
    else if (ts.isFunctionDeclaration(n) && /props/i.test(named(n.name)))
      readBlock(named(n.name), n, "factory", n);
    else if (ts.isVariableStatement(n)) {
      for (const d of n.declarationList.declarations) {
        const id = named(d.name),
          v = unwrap(d.initializer);
        if (!v || !id) continue;
        if (ts.isObjectLiteralExpression(v) || /props/i.test(id))
          readBlock(id, d, "object", v);
        if (ts.isCallExpression(v) && named(v.expression) === "defineComponent")
          slotRoles(id, v);
      }
    } else if (ts.isExportAssignment(n)) {
      const v = unwrap(n.expression);
      if (ts.isIdentifier(v)) out.def = v.text;
      if (ts.isObjectLiteralExpression(v) && /props?(\.[^/]+)?$/i.test(path)) {
        readBlock("defaultPropsMap", n, "props-file", v);
        out.def = "defaultPropsMap";
      }
    }
  }
  // Only accept a local function's own props binding, tied to a named type.
  // The Python resolver follows the same imports as for the API table.
  const bindings = [];
  let hasDefaultProps = false;
  function bindingDefaults(binding, type, component) {
    if (
      !binding ||
      !ts.isObjectBindingPattern(binding) ||
      !type ||
      !ts.isTypeReferenceNode(type) ||
      !named(type.typeName)
    )
      return;
    for (const item of binding.elements) {
      const key = named(item.propertyName || item.name);
      const value = literal(item.initializer);
      if (key && value && ts.isIdentifier(item.name))
        bindings.push([named(type.typeName), component, key, ...value]);
    }
  }
  function boundRoles(binding, type, component, body) {
    if (!ts.isObjectBindingPattern(binding) || !ts.isTypeReferenceNode(type)
        || named(type.typeName) !== component + "Props") return;
    const id = component.replace(/^Internal/, "") + "Props";
    const local = (name) => {
      const all = source.statements.filter((s) => ts.isInterfaceDeclaration(s) && named(s.name) === name);
      return all.length === 1 ? all[0] : undefined;
    };
    const parent = (n) => n?.heritageClauses?.length === 1 && n.heritageClauses[0].types.length === 1
      ? n.heritageClauses[0].types[0] : undefined;
    if (id !== named(type.typeName)) {
      const child = local(named(type.typeName));
      if (named(parent(child)?.expression) !== id
          || !child.members.every((m) => named(m.name).startsWith("_"))) return;
    }
    const props = local(id), base = parent(props);
    if (named(base?.expression) !== "Omit" || base.typeArguments?.length !== 2) return;
    const [external, keys] = base.typeArguments;
    if (!ts.isTypeReferenceNode(external)
        || !out.imports.some(([k, lib]) => k === named(external.typeName) && !lib.startsWith("."))) return;
    const omitted = (ts.isUnionTypeNode(keys) ? keys.types : [keys])
      .map((k) => ts.isLiteralTypeNode(k) && named(k.literal));
    if (!omitted.every(Boolean)) return;
    const direct = new Map();
    for (const m of binding.elements) {
      if (!m.dotDotDotToken && !m.propertyName && !m.initializer && ts.isIdentifier(m.name))
        direct.set(m.name.text, line(m));
    }
    const targets = props.members.filter((m) => ts.isPropertySignature(m)
      && m.type?.kind === ts.SyntaxKind.StringKeyword && direct.has(named(m.name)));
    if (!targets.length) return;
    const invoked = new Set(), passed = new Set();
    function uses(n) {
      if (ts.isCallExpression(n)) {
        if (ts.isIdentifier(n.expression)) invoked.add(n.expression.text);
        for (const arg of n.arguments) if (ts.isIdentifier(arg)) passed.add(arg.text);
      }
      // A nested binding of the same name makes textual use ambiguous.
      if ((ts.isBindingElement(n) && n.parent !== binding) || ts.isVariableDeclaration(n)
          || ts.isParameter(n) || ts.isFunctionDeclaration(n) || ts.isClassDeclaration(n))
        direct.delete(named(n.name));
      ts.forEachChild(n, uses);
    }
    uses(body);
    const strings = targets.filter((m) => direct.has(named(m.name)) && passed.has(named(m.name)))
      .map((m) => [named(m.name), line(m)]);
    const calls = [...direct].filter(([name]) => invoked.has(name) && !omitted.includes(name));
    if (strings.length && calls.length) out.roles.push([id, "callback", strings, calls]);
  }
  function reactDefaults(fn) {
    const first = fn.parameters[0];
    if (!first || first.initializer || first.dotDotDotToken) return;
    let declared = first.type,
      owner = fn.parent;
    if (
      ts.isCallExpression(owner) &&
      owner.arguments[0] === fn &&
      ["forwardRef", "React.forwardRef"].includes(
        owner.expression.getText(source),
      )
    ) {
      declared ??= owner.typeArguments?.[1];
      owner = owner.parent;
    }
    if (ts.isVariableDeclaration(owner)) {
      const statement = owner.parent.parent;
      if (
        !ts.isVariableStatement(statement) ||
        !ts.isSourceFile(statement.parent)
      )
        return;
      const type = owner.type;
      if (
        type &&
        ts.isTypeReferenceNode(type) &&
        [
          "FC",
          "React.FC",
          "FunctionComponent",
          "React.FunctionComponent",
        ].includes(type.typeName.getText(source))
      )
        declared ??= type.typeArguments?.[0];
    } else if (!ts.isFunctionDeclaration(fn) || !ts.isSourceFile(owner)) return;
    const component = named(
      ts.isFunctionDeclaration(fn) ? fn.name : owner.name,
    );
    if (!declared || !/^[A-Z]/.test(component)) return;
    bindingDefaults(first.name, declared, component);
    if (!ts.isIdentifier(first.name) || !ts.isBlock(fn.body)) return;
    const firstStmt = fn.body.statements[0];
    if (
      !firstStmt ||
      !ts.isVariableStatement(firstStmt) ||
      !(firstStmt.declarationList.flags & ts.NodeFlags.Const)
    )
      return;
    const d = firstStmt.declarationList.declarations[0];
    if (
      d?.initializer &&
      ts.isIdentifier(d.initializer) &&
      d.initializer.text === first.name.text
    ) {
      bindingDefaults(d.name, declared, component);
      boundRoles(d.name, declared, component, fn.body);
    }
  }
  function visit(n) {
    if (setup && ts.isIdentifier(n)) {
      uses.set(n.text, (uses.get(n.text) || 0) + 1);
      if (n.text === "withDefaults") defaultsCall = n.parent;
    }
    // With legacy React defaults a destructuring fallback need never run.
    // Do not try to infer the React version or the order of wrappers.
    if (
      (ts.isIdentifier(n) || ts.isStringLiteral(n)) &&
      n.text === "defaultProps"
    )
      hasDefaultProps = true;
    if (
      (ts.isFunctionDeclaration(n) && n.body) ||
      ts.isArrowFunction(n) ||
      ts.isFunctionExpression(n)
    )
      reactDefaults(n);
    if (ts.isPropertyAssignment(n) && named(n.name) === "props")
      readBlock("vueProps", n, "vue-options", n.initializer);
    if (ts.isCallExpression(n) && named(n.expression) === "defineProps")
      readBlock("defineProps", n, "defineProps", n);
    if (
      ts.isBinaryExpression(n) &&
      n.operatorToken.kind === ts.SyntaxKind.EqualsToken &&
      ts.isPropertyAccessExpression(n.left) &&
      n.left.name.text === "propTypes"
    ) {
      readBlock(
        (named(n.left.expression) || "React") + "Props",
        n,
        "propTypes",
        n.right,
      );
    }
    if (
      ts.isPropertyDeclaration(n) &&
      named(n.name) === "propTypes" &&
      n.initializer
    )
      readBlock(
        (named(n.parent.name) || "React") + "Props",
        n,
        "propTypes",
        n.initializer,
      );
    ts.forEachChild(n, visit);
  }
  visit(source);
  // A same-named helper in Vue setup is not a React component's default.
  if (setup && uses.has("withDefaults") && uses.has("defineProps"))
    setupDefaults();
  else if (!hasDefaultProps)
    for (const item of bindings) out.bindings.push(item);
}
function analyze([path, body]) {
  const out = {
    path,
    blocks: [],
    imports: [],
    errors: [],
    def: "",
    parameters: [],
    defaults: [],
    bindings: [],
    types: [],
    roles: [],
  };
  if (path.toLowerCase().endsWith(".vue")) {
    const re = /<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi;
    const noComments = body.replace(/<!--[\s\S]*?-->/g, (v) =>
      v.replace(/[^\n]/g, " "),
    );
    const single = noComments.match(/<script\b/gi)?.length === 1;
    for (const m of noComments.matchAll(re)) {
      const start = m.index + m[0].indexOf(">") + 1;
      const kind = /lang\s*=\s*['"](?:j|t)sx['"]/i.test(m[1])
        ? ts.ScriptKind.TSX
        : ts.ScriptKind.TS;
      const prefix = single && noComments.slice(0, m.index).trim();
      const setup =
        single &&
        m[0].startsWith("<script") &&
        m[0] === body.slice(m.index, m.index + m[0].length) &&
        /^\s+(?:setup(?:\s+lang\s*=\s*(?:"ts"|'ts'))?|lang\s*=\s*(?:"ts"|'ts')\s+setup)\s*$/.test(
          m[1],
        ) &&
        (!prefix ||
          (prefix.match(/<\/?template\b/gi)?.length === 2 &&
            /^<template(?:\s[^>]*)?>[\s\S]*<\/template\s*>$/.test(prefix)));
      parse(
        path,
        m[2],
        kind,
        body.slice(0, start).split("\n").length - 1,
        out,
        setup,
      );
    }
  } else
    parse(
      path,
      body,
      codeExt[path.split(".").pop().toLowerCase()] || ts.ScriptKind.TS,
      0,
      out,
    );
  return out;
}
(async () => {
  for await (const s of readline.createInterface({
    input: process.stdin,
    crlfDelay: Infinity,
  })) {
    const item = JSON.parse(s);
    try {
      process.stdout.write(JSON.stringify(analyze(item)) + "\n");
    } catch (e) {
      process.stdout.write(
        JSON.stringify({
          path: item[0],
          blocks: [],
          imports: [],
          errors: [{ code: "parse-failure" }],
        }) + "\n",
      );
    }
  }
})();
