export interface LanguageEntry {
  displayName: string;
  id: string;
  category: string;
  fileExtensions: readonly string[];
  syntaxHighlightingId: string;
  editorMode: "javascript" | "html" | "css" | "python" | "sql" | "json" | "plain";
  executionSupported: false;
  executionEngine: null;
  runtimeVersion: null;
  securityRestrictions: string;
  documentationUrl: string;
}

const languageGroups = [
  {
    category: "Web languages",
    names: "HTML|CSS|JavaScript|TypeScript|JSX|TSX|SCSS|Sass|Less|Stylus|XHTML|SVG|MathML|XML",
  },
  {
    category: "Web frameworks and functional languages",
    names: "Astro|Dart|Clojure|ClojureScript|PureScript|Elm|Reason|ReScript",
  },
  {
    category: "General-purpose programming",
    names: "Python|Java|C|C++|C#|C#.NET|PHP|Ruby|Go|Rust|Kotlin|Scala|Swift|Elixir|Erlang|Perl|Lua|R|F#|Groovy|Haskell|OCaml|Crystal|Nim|Zig|D|Julia",
  },
  {
    category: "Additional programming languages",
    names: "V|Odin|Pony|Ballerina|Vala|Hack|Q#|Solidity|Move|Assembly|Fortran|COBOL|Ada|Pascal|Delphi|Object Pascal|Smalltalk|Scheme|Common Lisp|Racket|Forth",
  },
  {
    category: "Database and query languages",
    names: "SQL|PL/SQL|T-SQL|PL/pgSQL|SQL/PSM|GraphQL SDL|SPARQL|Cypher|Gremlin|Datalog|PartiQL|N1QL|AQL|SurrealQL|CQL|InfluxQL|Flux|PromQL|KQL|SPL",
  },
  {
    category: "Shell languages",
    names: "Bash|Shell Script|PowerShell|Zsh|Fish Shell|AWK|Tcl",
  },
  {
    category: "Configuration languages",
    names: "YAML|JSON|JSON5|JSONC|TOML|HCL|Nix|Starlark|Dhall|CUE|Jsonnet",
  },
  {
    category: "Markup and documentation",
    names: "Markdown|MDX|Pug|Haml|Slim|Gherkin|Protocol Buffers|Web IDL|ASN.1|XSD|DTD|Relax NG",
  },
  {
    category: "Security and policy languages",
    names: "Rego|YARA|Sigma|Suricata Rules|XPath|XQuery",
  },
  {
    category: "Graphics and compute",
    names: "GLSL|WGSL|HLSL|OpenCL C|Processing|WebAssembly Text (WAT)|G-code",
  },
  {
    category: "Data science and analytics",
    names: "MATLAB|SAS|Stata|DAX|MDX (Multidimensional Expressions)|SPSS Syntax",
  },
  {
    category: "Data transformation",
    names: "JSONata|jq|JMESPath",
  },
  {
    category: "Template languages",
    names: "Liquid|Handlebars|EJS|ERB|Twig|Jinja|Mustache|Velocity|FreeMarker",
  },
  {
    category: "Publishing and typesetting",
    names: "XSLT|PostScript|LaTeX",
  },
] as const;

const idOverrides: Readonly<Record<string, string>> = {
  "C#": "csharp",
  "C#.NET": "csharp-dotnet",
  "C++": "cpp",
  "F#": "fsharp",
  "Q#": "qsharp",
  "GraphQL SDL": "graphql-sdl",
  "MDX (Multidimensional Expressions)": "mdx-query",
  "WebAssembly Text (WAT)": "wat",
  "OpenCL C": "opencl-c",
  "Protocol Buffers": "protocol-buffers",
  "Web IDL": "web-idl",
  "ASN.1": "asn1",
  "Relax NG": "relax-ng",
  "Suricata Rules": "suricata-rules",
  "G-code": "gcode",
  "Shell Script": "shell-script",
  "Common Lisp": "common-lisp",
  "Object Pascal": "object-pascal",
  "SQL/PSM": "sql-psm",
  "PL/SQL": "plsql",
  "T-SQL": "tsql",
  "PL/pgSQL": "plpgsql",
  "InfluxQL": "influxql",
  "Fish Shell": "fish-shell",
  "SPSS Syntax": "spss-syntax",
};

const extensionById: Readonly<Record<string, readonly string[]>> = {
  html: [".html", ".htm"],
  css: [".css"],
  javascript: [".js", ".mjs", ".cjs"],
  typescript: [".ts", ".mts", ".cts"],
  jsx: [".jsx"],
  tsx: [".tsx"],
  scss: [".scss"],
  sass: [".sass"],
  less: [".less"],
  stylus: [".styl"],
  xhtml: [".xhtml"],
  xml: [".xml"],
  svg: [".svg"],
  mathml: [".mml"],
  astro: [".astro"],
  dart: [".dart"],
  clojure: [".clj", ".cljc", ".edn"],
  clojurescript: [".cljs", ".cljc"],
  purescript: [".purs"],
  elm: [".elm"],
  reason: [".re", ".rei"],
  rescript: [".res", ".resi"],
  python: [".py", ".pyw"],
  java: [".java"],
  c: [".c", ".h"],
  cpp: [".cpp", ".cc", ".cxx", ".hpp"],
  csharp: [".cs"],
  "csharp-dotnet": [".cs"],
  php: [".php"],
  ruby: [".rb"],
  go: [".go"],
  rust: [".rs"],
  kotlin: [".kt", ".kts"],
  scala: [".scala", ".sc"],
  swift: [".swift"],
  elixir: [".ex", ".exs"],
  erlang: [".erl", ".hrl"],
  perl: [".pl", ".pm"],
  lua: [".lua"],
  r: [".r", ".R"],
  fsharp: [".fs", ".fsi", ".fsx"],
  groovy: [".groovy", ".gvy"],
  haskell: [".hs", ".lhs"],
  ocaml: [".ml", ".mli"],
  crystal: [".cr"],
  nim: [".nim"],
  zig: [".zig"],
  d: [".d"],
  julia: [".jl"],
  v: [".v"],
  odin: [".odin"],
  pony: [".pony"],
  ballerina: [".bal"],
  vala: [".vala", ".vapi"],
  hack: [".hack"],
  qsharp: [".qs"],
  solidity: [".sol"],
  move: [".move"],
  assembly: [".asm", ".s"],
  fortran: [".f", ".f90", ".f95"],
  cobol: [".cob", ".cbl"],
  ada: [".adb", ".ads"],
  pascal: [".pas"],
  delphi: [".pas", ".dpr"],
  "object-pascal": [".pas"],
  smalltalk: [".st"],
  scheme: [".scm", ".ss"],
  "common-lisp": [".lisp", ".lsp"],
  racket: [".rkt"],
  forth: [".fth", ".4th"],
  sql: [".sql"],
  plsql: [".pls", ".sql"],
  tsql: [".sql"],
  plpgsql: [".sql"],
  "sql-psm": [".sql"],
  "graphql-sdl": [".graphql", ".gql"],
  sparql: [".rq", ".sparql"],
  cypher: [".cypher", ".cql"],
  gremlin: [".gremlin"],
  datalog: [".dl"],
  partiql: [".sql"],
  n1ql: [".n1ql"],
  aql: [".aql"],
  surrealql: [".surql"],
  cql: [".cql"],
  influxql: [".sql"],
  flux: [".flux"],
  promql: [".promql"],
  kql: [".kql"],
  spl: [".spl"],
  bash: [".sh", ".bash"],
  "shell-script": [".sh"],
  powershell: [".ps1", ".psm1"],
  zsh: [".zsh"],
  "fish-shell": [".fish"],
  awk: [".awk"],
  tcl: [".tcl"],
  yaml: [".yaml", ".yml"],
  json: [".json"],
  json5: [".json5"],
  jsonc: [".jsonc"],
  toml: [".toml"],
  hcl: [".hcl", ".tf"],
  nix: [".nix"],
  starlark: [".bzl", ".star"],
  dhall: [".dhall"],
  cue: [".cue"],
  jsonnet: [".jsonnet", ".libsonnet"],
  markdown: [".md", ".markdown"],
  mdx: [".mdx"],
  pug: [".pug"],
  haml: [".haml"],
  slim: [".slim"],
  gherkin: [".feature"],
  "protocol-buffers": [".proto"],
  "web-idl": [".webidl"],
  asn1: [".asn", ".asn1"],
  xsd: [".xsd"],
  dtd: [".dtd"],
  "relax-ng": [".rng", ".rnc"],
  rego: [".rego"],
  yara: [".yar", ".yara"],
  sigma: [".yml"],
  "suricata-rules": [".rules"],
  xpath: [".xpath"],
  xquery: [".xq", ".xquery"],
  glsl: [".glsl", ".vert", ".frag"],
  wgsl: [".wgsl"],
  hlsl: [".hlsl"],
  "opencl-c": [".cl"],
  processing: [".pde"],
  wat: [".wat"],
  gcode: [".gcode", ".nc"],
  matlab: [".m"],
  sas: [".sas"],
  stata: [".do", ".ado"],
  dax: [".dax"],
  "mdx-query": [".mdx"],
  "spss-syntax": [".sps"],
  jsonata: [".jsonata"],
  jq: [".jq"],
  jmespath: [".jmespath"],
  liquid: [".liquid"],
  handlebars: [".hbs", ".handlebars"],
  ejs: [".ejs"],
  erb: [".erb"],
  twig: [".twig"],
  jinja: [".jinja", ".j2"],
  mustache: [".mustache"],
  velocity: [".vm"],
  freemarker: [".ftl"],
  xslt: [".xsl", ".xslt"],
  postscript: [".ps", ".eps"],
  latex: [".tex"],
};

const editorModeById: Readonly<Record<string, LanguageEntry["editorMode"]>> = {
  javascript: "javascript",
  typescript: "javascript",
  jsx: "javascript",
  tsx: "javascript",
  html: "html",
  xhtml: "html",
  css: "css",
  python: "python",
  sql: "sql",
  json: "json",
};

const documentationUrls: Readonly<Record<string, string>> = {
  html: "https://developer.mozilla.org/docs/Web/HTML",
  css: "https://developer.mozilla.org/docs/Web/CSS",
  javascript: "https://developer.mozilla.org/docs/Web/JavaScript",
  xml: "https://developer.mozilla.org/docs/Web/XML",
  clojure: "https://clojure.org/guides/getting_started",
  typescript: "https://www.typescriptlang.org/docs/",
  python: "https://docs.python.org/3/",
  java: "https://docs.oracle.com/en/java/",
  go: "https://go.dev/doc/",
  rust: "https://doc.rust-lang.org/book/",
  sql: "https://www.postgresql.org/docs/current/sql.html",
  json: "https://www.json.org/json-en.html",
  markdown: "https://www.markdownguide.org/",
  php: "https://www.php.net/docs.php",
  ruby: "https://www.ruby-lang.org/en/documentation/",
  swift: "https://www.swift.org/documentation/",
};

function languageId(name: string): string {
  return (
    idOverrides[name] ??
    name
      .toLowerCase()
      .replace(/\([^)]*\)/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
  );
}

export const languageCatalog: readonly LanguageEntry[] = languageGroups.flatMap(({ category, names }) =>
  names.split("|").map((displayName) => {
    const id = languageId(displayName);
    return {
      displayName,
      id,
      category,
      fileExtensions: extensionById[id] ?? [],
      syntaxHighlightingId: id,
      editorMode: editorModeById[id] ?? "plain",
      executionSupported: false,
      executionEngine: null,
      runtimeVersion: null,
      securityRestrictions: "Execution is disabled. Code remains in this browser unless you save it locally or download it.",
      documentationUrl:
        documentationUrls[id] ?? `https://devdocs.io/#q=${encodeURIComponent(displayName)}`,
    };
  }),
);

export const languageCategories = [...new Set(languageCatalog.map(({ category }) => category))];

export function getStarterCode(languageId: string): string {
  const starters: Readonly<Record<string, string>> = {
    python: 'print("Hello, IT Club!")\n',
    javascript: 'const message = "Hello, IT Club!";\nconsole.log(message);\n',
    typescript: 'const message: string = "Hello, IT Club!";\nconsole.log(message);\n',
    jsx: 'export default function App() {\n  return <h1>Hello, IT Club!</h1>;\n}\n',
    tsx: 'export default function App() {\n  return <h1>Hello, IT Club!</h1>;\n}\n',
    html: '<!doctype html>\n<html lang="en">\n  <body>\n    <h1>Hello, IT Club!</h1>\n  </body>\n</html>\n',
    sql: "SELECT 'Hello, IT Club!' AS message;\n",
    json: '{\n  "message": "Hello, IT Club!"\n}\n',
  };

  return starters[languageId] ?? "";
}