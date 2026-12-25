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
function parse(path, text, kind, offset, out) {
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
  function readBlock(id, n, label, value, heritage = []) {
    const members = [],
      refs = [],
      skip = [];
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
            skip.push(line(v));
            return;
          }
          const names = (ts.isUnionTypeNode(keys) ? keys.types : [keys]).map(
            (k) => (ts.isLiteralTypeNode(k) ? named(k.literal) : ""),
          );
          if (names.length && names.every(Boolean) && named(base.typeName))
            refs.push({ name: named(base.typeName), op: key, keys: names });
          else skip.push(line(v));
          return;
        }
        if (key) refs.push({ name: key });
        else skip.push(line(v));
        return;
      }
      if (ts.isTypeQueryNode(v)) {
        const k = named(v.exprName);
        if (k) refs.push({ name: k });
        return;
      }
      if (ts.isIdentifier(v)) {
        refs.push({ name: v.text });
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
            v.arguments.forEach(collect);
            return;
          }
          collect(v.typeArguments?.[0] || v.arguments[0]);
        } else skip.push(line(v));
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
        skip.push(line(v));
        return;
      }
      const directVue =
        (["vue-options", "defineProps", "props-file"].includes(label) ||
          (label === "object" && /props$/i.test(id))) &&
        cleanObject(v);
      for (const m of list) {
        if (ts.isSpreadAssignment(m)) {
          collect(m.expression);
          continue;
        }
        const key = named(m.name);
        if (key) {
          members.push([key, line(m)]);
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
        } else skip.push(line(m));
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
      out.blocks.push({ id, label, line: line(n), members, refs, skip });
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
    )
      bindingDefaults(d.name, declared, component);
  }
  function visit(n) {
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
  if (!hasDefaultProps) for (const item of bindings) out.bindings.push(item);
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
  };
  if (path.toLowerCase().endsWith(".vue")) {
    const re = /<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi;
    const noComments = body.replace(/<!--[\s\S]*?-->/g, (v) =>
      v.replace(/[^\n]/g, " "),
    );
    for (const m of noComments.matchAll(re)) {
      const start = m.index + m[0].indexOf(">") + 1;
      const kind = /lang\s*=\s*['"](?:j|t)sx['"]/i.test(m[1])
        ? ts.ScriptKind.TSX
        : ts.ScriptKind.TS;
      parse(path, m[2], kind, body.slice(0, start).split("\n").length - 1, out);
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
