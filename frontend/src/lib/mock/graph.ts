/**
 * mock 模式的函数图采样（确定性，不联网）。
 *
 * 为什么自己写一个迷你求值器：mock 要能画出**真实曲线**，演示时函数图不能是空的；
 * 又不能用 `new Function` 直接跑用户输入的表达式（那是把任意代码执行权交出去）。
 *
 * 支持：数字、x、+ - * / ^、括号；其余写法按不支持处理并返回空采样。
 */

export type SampledPoint = [number, number];

const TOKEN_RE = /\d+(?:\.\d+)?|x|\+|\-|\*\/|\^|\(|\)|\*|\//g;

type Token = string;

function tokenize(expr: string): Token[] {
  const tokens: string[] = [];
  let match: RegExpExecArray | null;
  TOKEN_RE.lastIndex = 0;
  while ((match = TOKEN_RE.exec(expr)) !== null) {
    tokens.push(match[0]);
  }
  return tokens;
}

class Parser {
  private pos = 0;

  constructor(private readonly tokens: Token[]) {}

  private peek(): Token | undefined {
    return this.tokens[this.pos];
  }

  private next(): Token {
    const token = this.tokens[this.pos];
    this.pos += 1;
    return token;
  }

  parse(): (x: number) => number {
    const fn = this.parseExpr();
    if (this.peek() !== undefined) {
      throw new Error("表达式尾部有多余内容");
    }
    return fn;
  }

  private parseExpr(): (x: number) => number {
    let left = this.parseTerm();
    while (this.peek() === "+" || this.peek() === "-") {
      const op = this.next();
      const right = this.parseTerm();
      const prev = left;
      left = op === "+" ? (x) => prev(x) + right(x) : (x) => prev(x) - right(x);
    }
    return left;
  }

  private parseTerm(): (x: number) => number {
    let left = this.parseFactor();
    while (this.peek() === "*" || this.peek() === "/") {
      const op = this.next();
      const right = this.parseFactor();
      const prev = left;
      left = op === "*" ? (x) => prev(x) * right(x) : (x) => prev(x) / right(x);
    }
    return left;
  }

  private parseFactor(): (x: number) => number {
    const token = this.peek();
    if (token === "-") {
      this.next();
      const inner = this.parseFactor();
      return (x) => -inner(x);
    }
    if (token === "+") {
      this.next();
      return this.parseFactor();
    }
    return this.parsePower();
  }

  private parsePower(): (x: number) => number {
    const base = this.parseAtom();
    if (this.peek() === "^") {
      this.next();
      const exponent = this.parseFactor();
      return (x) => base(x) ** exponent(x);
    }
    return base;
  }

  private parseAtom(): (x: number) => number {
    const token = this.next();
    if (token === undefined) throw new Error("表达式为空");
    if (token === "(") {
      const inner = this.parseExpr();
      if (this.next() !== ")") throw new Error("括号不匹配");
      return inner;
    }
    if (token === "x") return (x: number) => x;
    if (/^\d/.test(token)) {
      const value = Number(token);
      return () => value;
    }
    throw new Error(`无法解析的记号：${token}`);
  }
}

/** 把参数替换成具体数值（只替换独立标识符）。 */
export function substituteParams(
  expr: string,
  params: { name: string; value: number }[],
): string {
  let out = expr;
  for (const param of params) {
    out = out.replace(new RegExp(`\\b${param.name}\\b`, "g"), String(param.value));
  }
  return out;
}

/** 采样一条曲线；解析不了就返回空数组（页面会显示"没有采样点"）。 */
export function sampleCurve(
  expr: string,
  xmin: number,
  xmax: number,
  samples = 201,
): SampledPoint[] {
  let fn: (x: number) => number;
  try {
    fn = new Parser(tokenize(expr.replace(/\^/g, "^"))).parse();
  } catch {
    return [];
  }
  const points: SampledPoint[] = [];
  const step = (xmax - xmin) / (samples - 1);
  for (let i = 0; i < samples; i += 1) {
    const x = xmin + i * step;
    let y = 0;
    try {
      y = fn(x);
    } catch {
      continue;
    }
    if (!Number.isFinite(y) || Math.abs(y) > 1e6) continue;
    points.push([Number(x.toFixed(4)), Number(y.toFixed(4))]);
  }
  return points;
}

/** 零点：符号变化处线性插值。 */
export function findZeros(points: SampledPoint[]): SampledPoint[] {
  const zeros: SampledPoint[] = [];
  for (let i = 0; i < points.length - 1; i += 1) {
    const [x1, y1] = points[i];
    const [x2, y2] = points[i + 1];
    if (y1 === 0) {
      zeros.push([x1, 0]);
    } else if (y1 * y2 < 0) {
      const t = y1 / (y1 - y2);
      zeros.push([Number((x1 + t * (x2 - x1)).toFixed(4)), 0]);
    }
  }
  return zeros;
}

/** 二次函数的顶点（a ≠ 0 时）：给关键点用。 */
export function parabolaVertex(expr: string): { x: number; y: number } | null {
  const match = expr.replace(/\s/g, "").match(/^([-+]?\d*\.?\d*)\*?x\^?2([-+]\d*\.?\d*)?\*?x?([-+]\d*\.?\d*)?$/);
  if (!match) return null;
  const a = match[1] === "" || match[1] === "+" ? 1 : match[1] === "-" ? -1 : Number(match[1]);
  if (!Number.isFinite(a) || a === 0) return null;
  const b = match[2] ? Number(match[2]) : 0;
  const c = match[3] ? Number(match[3]) : 0;
  const h = -b / (2 * a);
  return { x: Number(h.toFixed(4)), y: Number((a * h * h + b * h + c).toFixed(4)) };
}
