// ../bin/vendor/marked.js
function _getDefaults() {
  return {
    async: false,
    breaks: false,
    extensions: null,
    gfm: true,
    hooks: null,
    pedantic: false,
    renderer: null,
    silent: false,
    tokenizer: null,
    walkTokens: null
  };
}
var _defaults = _getDefaults();
function changeDefaults(newDefaults) {
  _defaults = newDefaults;
}
var escapeTest = /[&<>"']/;
var escapeReplace = new RegExp(escapeTest.source, "g");
var escapeTestNoEncode = /[<>"']|&(?!(#\d{1,7}|#[Xx][a-fA-F0-9]{1,6}|\w+);)/;
var escapeReplaceNoEncode = new RegExp(escapeTestNoEncode.source, "g");
var escapeReplacements = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;"
};
var getEscapeReplacement = (ch) => escapeReplacements[ch];
function escape$1(html2, encode) {
  if (encode) {
    if (escapeTest.test(html2)) {
      return html2.replace(escapeReplace, getEscapeReplacement);
    }
  } else {
    if (escapeTestNoEncode.test(html2)) {
      return html2.replace(escapeReplaceNoEncode, getEscapeReplacement);
    }
  }
  return html2;
}
var unescapeTest = /&(#(?:\d+)|(?:#x[0-9A-Fa-f]+)|(?:\w+));?/ig;
function unescape(html2) {
  return html2.replace(unescapeTest, (_, n) => {
    n = n.toLowerCase();
    if (n === "colon")
      return ":";
    if (n.charAt(0) === "#") {
      return n.charAt(1) === "x" ? String.fromCharCode(parseInt(n.substring(2), 16)) : String.fromCharCode(+n.substring(1));
    }
    return "";
  });
}
var caret = /(^|[^\[])\^/g;
function edit(regex, opt) {
  let source = typeof regex === "string" ? regex : regex.source;
  opt = opt || "";
  const obj = {
    replace: (name, val) => {
      let valSource = typeof val === "string" ? val : val.source;
      valSource = valSource.replace(caret, "$1");
      source = source.replace(name, valSource);
      return obj;
    },
    getRegex: () => {
      return new RegExp(source, opt);
    }
  };
  return obj;
}
function cleanUrl(href) {
  try {
    href = encodeURI(href).replace(/%25/g, "%");
  } catch (e) {
    return null;
  }
  return href;
}
var noopTest = { exec: () => null };
function splitCells(tableRow, count) {
  const row = tableRow.replace(/\|/g, (match, offset, str) => {
    let escaped = false;
    let curr = offset;
    while (--curr >= 0 && str[curr] === "\\")
      escaped = !escaped;
    if (escaped) {
      return "|";
    } else {
      return " |";
    }
  }), cells = row.split(/ \|/);
  let i = 0;
  if (!cells[0].trim()) {
    cells.shift();
  }
  if (cells.length > 0 && !cells[cells.length - 1].trim()) {
    cells.pop();
  }
  if (count) {
    if (cells.length > count) {
      cells.splice(count);
    } else {
      while (cells.length < count)
        cells.push("");
    }
  }
  for (; i < cells.length; i++) {
    cells[i] = cells[i].trim().replace(/\\\|/g, "|");
  }
  return cells;
}
function rtrim(str, c, invert) {
  const l = str.length;
  if (l === 0) {
    return "";
  }
  let suffLen = 0;
  while (suffLen < l) {
    const currChar = str.charAt(l - suffLen - 1);
    if (currChar === c && !invert) {
      suffLen++;
    } else if (currChar !== c && invert) {
      suffLen++;
    } else {
      break;
    }
  }
  return str.slice(0, l - suffLen);
}
function findClosingBracket(str, b) {
  if (str.indexOf(b[1]) === -1) {
    return -1;
  }
  let level = 0;
  for (let i = 0; i < str.length; i++) {
    if (str[i] === "\\") {
      i++;
    } else if (str[i] === b[0]) {
      level++;
    } else if (str[i] === b[1]) {
      level--;
      if (level < 0) {
        return i;
      }
    }
  }
  return -1;
}
function outputLink(cap, link3, raw, lexer2) {
  const href = link3.href;
  const title = link3.title ? escape$1(link3.title) : null;
  const text = cap[1].replace(/\\([\[\]])/g, "$1");
  if (cap[0].charAt(0) !== "!") {
    lexer2.state.inLink = true;
    const token = {
      type: "link",
      raw,
      href,
      title,
      text,
      tokens: lexer2.inlineTokens(text)
    };
    lexer2.state.inLink = false;
    return token;
  }
  return {
    type: "image",
    raw,
    href,
    title,
    text: escape$1(text)
  };
}
function indentCodeCompensation(raw, text) {
  const matchIndentToCode = raw.match(/^(\s+)(?:```)/);
  if (matchIndentToCode === null) {
    return text;
  }
  const indentToCode = matchIndentToCode[1];
  return text.split("\n").map((node) => {
    const matchIndentInNode = node.match(/^\s+/);
    if (matchIndentInNode === null) {
      return node;
    }
    const [indentInNode] = matchIndentInNode;
    if (indentInNode.length >= indentToCode.length) {
      return node.slice(indentToCode.length);
    }
    return node;
  }).join("\n");
}
var _Tokenizer = class {
  options;
  rules;
  // set by the lexer
  lexer;
  // set by the lexer
  constructor(options2) {
    this.options = options2 || _defaults;
  }
  space(src) {
    const cap = this.rules.block.newline.exec(src);
    if (cap && cap[0].length > 0) {
      return {
        type: "space",
        raw: cap[0]
      };
    }
  }
  code(src) {
    const cap = this.rules.block.code.exec(src);
    if (cap) {
      const text = cap[0].replace(/^ {1,4}/gm, "");
      return {
        type: "code",
        raw: cap[0],
        codeBlockStyle: "indented",
        text: !this.options.pedantic ? rtrim(text, "\n") : text
      };
    }
  }
  fences(src) {
    const cap = this.rules.block.fences.exec(src);
    if (cap) {
      const raw = cap[0];
      const text = indentCodeCompensation(raw, cap[3] || "");
      return {
        type: "code",
        raw,
        lang: cap[2] ? cap[2].trim().replace(this.rules.inline.anyPunctuation, "$1") : cap[2],
        text
      };
    }
  }
  heading(src) {
    const cap = this.rules.block.heading.exec(src);
    if (cap) {
      let text = cap[2].trim();
      if (/#$/.test(text)) {
        const trimmed = rtrim(text, "#");
        if (this.options.pedantic) {
          text = trimmed.trim();
        } else if (!trimmed || / $/.test(trimmed)) {
          text = trimmed.trim();
        }
      }
      return {
        type: "heading",
        raw: cap[0],
        depth: cap[1].length,
        text,
        tokens: this.lexer.inline(text)
      };
    }
  }
  hr(src) {
    const cap = this.rules.block.hr.exec(src);
    if (cap) {
      return {
        type: "hr",
        raw: cap[0]
      };
    }
  }
  blockquote(src) {
    const cap = this.rules.block.blockquote.exec(src);
    if (cap) {
      let text = cap[0].replace(/\n {0,3}((?:=+|-+) *)(?=\n|$)/g, "\n    $1");
      text = rtrim(text.replace(/^ *>[ \t]?/gm, ""), "\n");
      const top = this.lexer.state.top;
      this.lexer.state.top = true;
      const tokens = this.lexer.blockTokens(text);
      this.lexer.state.top = top;
      return {
        type: "blockquote",
        raw: cap[0],
        tokens,
        text
      };
    }
  }
  list(src) {
    let cap = this.rules.block.list.exec(src);
    if (cap) {
      let bull = cap[1].trim();
      const isordered = bull.length > 1;
      const list2 = {
        type: "list",
        raw: "",
        ordered: isordered,
        start: isordered ? +bull.slice(0, -1) : "",
        loose: false,
        items: []
      };
      bull = isordered ? `\\d{1,9}\\${bull.slice(-1)}` : `\\${bull}`;
      if (this.options.pedantic) {
        bull = isordered ? bull : "[*+-]";
      }
      const itemRegex = new RegExp(`^( {0,3}${bull})((?:[	 ][^\\n]*)?(?:\\n|$))`);
      let raw = "";
      let itemContents = "";
      let endsWithBlankLine = false;
      while (src) {
        let endEarly = false;
        if (!(cap = itemRegex.exec(src))) {
          break;
        }
        if (this.rules.block.hr.test(src)) {
          break;
        }
        raw = cap[0];
        src = src.substring(raw.length);
        let line = cap[2].split("\n", 1)[0].replace(/^\t+/, (t) => " ".repeat(3 * t.length));
        let nextLine = src.split("\n", 1)[0];
        let indent = 0;
        if (this.options.pedantic) {
          indent = 2;
          itemContents = line.trimStart();
        } else {
          indent = cap[2].search(/[^ ]/);
          indent = indent > 4 ? 1 : indent;
          itemContents = line.slice(indent);
          indent += cap[1].length;
        }
        let blankLine = false;
        if (!line && /^ *$/.test(nextLine)) {
          raw += nextLine + "\n";
          src = src.substring(nextLine.length + 1);
          endEarly = true;
        }
        if (!endEarly) {
          const nextBulletRegex = new RegExp(`^ {0,${Math.min(3, indent - 1)}}(?:[*+-]|\\d{1,9}[.)])((?:[ 	][^\\n]*)?(?:\\n|$))`);
          const hrRegex = new RegExp(`^ {0,${Math.min(3, indent - 1)}}((?:- *){3,}|(?:_ *){3,}|(?:\\* *){3,})(?:\\n+|$)`);
          const fencesBeginRegex = new RegExp(`^ {0,${Math.min(3, indent - 1)}}(?:\`\`\`|~~~)`);
          const headingBeginRegex = new RegExp(`^ {0,${Math.min(3, indent - 1)}}#`);
          while (src) {
            const rawLine = src.split("\n", 1)[0];
            nextLine = rawLine;
            if (this.options.pedantic) {
              nextLine = nextLine.replace(/^ {1,4}(?=( {4})*[^ ])/g, "  ");
            }
            if (fencesBeginRegex.test(nextLine)) {
              break;
            }
            if (headingBeginRegex.test(nextLine)) {
              break;
            }
            if (nextBulletRegex.test(nextLine)) {
              break;
            }
            if (hrRegex.test(src)) {
              break;
            }
            if (nextLine.search(/[^ ]/) >= indent || !nextLine.trim()) {
              itemContents += "\n" + nextLine.slice(indent);
            } else {
              if (blankLine) {
                break;
              }
              if (line.search(/[^ ]/) >= 4) {
                break;
              }
              if (fencesBeginRegex.test(line)) {
                break;
              }
              if (headingBeginRegex.test(line)) {
                break;
              }
              if (hrRegex.test(line)) {
                break;
              }
              itemContents += "\n" + nextLine;
            }
            if (!blankLine && !nextLine.trim()) {
              blankLine = true;
            }
            raw += rawLine + "\n";
            src = src.substring(rawLine.length + 1);
            line = nextLine.slice(indent);
          }
        }
        if (!list2.loose) {
          if (endsWithBlankLine) {
            list2.loose = true;
          } else if (/\n *\n *$/.test(raw)) {
            endsWithBlankLine = true;
          }
        }
        let istask = null;
        let ischecked;
        if (this.options.gfm) {
          istask = /^\[[ xX]\] /.exec(itemContents);
          if (istask) {
            ischecked = istask[0] !== "[ ] ";
            itemContents = itemContents.replace(/^\[[ xX]\] +/, "");
          }
        }
        list2.items.push({
          type: "list_item",
          raw,
          task: !!istask,
          checked: ischecked,
          loose: false,
          text: itemContents,
          tokens: []
        });
        list2.raw += raw;
      }
      list2.items[list2.items.length - 1].raw = raw.trimEnd();
      list2.items[list2.items.length - 1].text = itemContents.trimEnd();
      list2.raw = list2.raw.trimEnd();
      for (let i = 0; i < list2.items.length; i++) {
        this.lexer.state.top = false;
        list2.items[i].tokens = this.lexer.blockTokens(list2.items[i].text, []);
        if (!list2.loose) {
          const spacers = list2.items[i].tokens.filter((t) => t.type === "space");
          const hasMultipleLineBreaks = spacers.length > 0 && spacers.some((t) => /\n.*\n/.test(t.raw));
          list2.loose = hasMultipleLineBreaks;
        }
      }
      if (list2.loose) {
        for (let i = 0; i < list2.items.length; i++) {
          list2.items[i].loose = true;
        }
      }
      return list2;
    }
  }
  html(src) {
    const cap = this.rules.block.html.exec(src);
    if (cap) {
      const token = {
        type: "html",
        block: true,
        raw: cap[0],
        pre: cap[1] === "pre" || cap[1] === "script" || cap[1] === "style",
        text: cap[0]
      };
      return token;
    }
  }
  def(src) {
    const cap = this.rules.block.def.exec(src);
    if (cap) {
      const tag2 = cap[1].toLowerCase().replace(/\s+/g, " ");
      const href = cap[2] ? cap[2].replace(/^<(.*)>$/, "$1").replace(this.rules.inline.anyPunctuation, "$1") : "";
      const title = cap[3] ? cap[3].substring(1, cap[3].length - 1).replace(this.rules.inline.anyPunctuation, "$1") : cap[3];
      return {
        type: "def",
        tag: tag2,
        raw: cap[0],
        href,
        title
      };
    }
  }
  table(src) {
    const cap = this.rules.block.table.exec(src);
    if (!cap) {
      return;
    }
    if (!/[:|]/.test(cap[2])) {
      return;
    }
    const headers = splitCells(cap[1]);
    const aligns = cap[2].replace(/^\||\| *$/g, "").split("|");
    const rows = cap[3] && cap[3].trim() ? cap[3].replace(/\n[ \t]*$/, "").split("\n") : [];
    const item = {
      type: "table",
      raw: cap[0],
      header: [],
      align: [],
      rows: []
    };
    if (headers.length !== aligns.length) {
      return;
    }
    for (const align of aligns) {
      if (/^ *-+: *$/.test(align)) {
        item.align.push("right");
      } else if (/^ *:-+: *$/.test(align)) {
        item.align.push("center");
      } else if (/^ *:-+ *$/.test(align)) {
        item.align.push("left");
      } else {
        item.align.push(null);
      }
    }
    for (const header of headers) {
      item.header.push({
        text: header,
        tokens: this.lexer.inline(header)
      });
    }
    for (const row of rows) {
      item.rows.push(splitCells(row, item.header.length).map((cell) => {
        return {
          text: cell,
          tokens: this.lexer.inline(cell)
        };
      }));
    }
    return item;
  }
  lheading(src) {
    const cap = this.rules.block.lheading.exec(src);
    if (cap) {
      return {
        type: "heading",
        raw: cap[0],
        depth: cap[2].charAt(0) === "=" ? 1 : 2,
        text: cap[1],
        tokens: this.lexer.inline(cap[1])
      };
    }
  }
  paragraph(src) {
    const cap = this.rules.block.paragraph.exec(src);
    if (cap) {
      const text = cap[1].charAt(cap[1].length - 1) === "\n" ? cap[1].slice(0, -1) : cap[1];
      return {
        type: "paragraph",
        raw: cap[0],
        text,
        tokens: this.lexer.inline(text)
      };
    }
  }
  text(src) {
    const cap = this.rules.block.text.exec(src);
    if (cap) {
      return {
        type: "text",
        raw: cap[0],
        text: cap[0],
        tokens: this.lexer.inline(cap[0])
      };
    }
  }
  escape(src) {
    const cap = this.rules.inline.escape.exec(src);
    if (cap) {
      return {
        type: "escape",
        raw: cap[0],
        text: escape$1(cap[1])
      };
    }
  }
  tag(src) {
    const cap = this.rules.inline.tag.exec(src);
    if (cap) {
      if (!this.lexer.state.inLink && /^<a /i.test(cap[0])) {
        this.lexer.state.inLink = true;
      } else if (this.lexer.state.inLink && /^<\/a>/i.test(cap[0])) {
        this.lexer.state.inLink = false;
      }
      if (!this.lexer.state.inRawBlock && /^<(pre|code|kbd|script)(\s|>)/i.test(cap[0])) {
        this.lexer.state.inRawBlock = true;
      } else if (this.lexer.state.inRawBlock && /^<\/(pre|code|kbd|script)(\s|>)/i.test(cap[0])) {
        this.lexer.state.inRawBlock = false;
      }
      return {
        type: "html",
        raw: cap[0],
        inLink: this.lexer.state.inLink,
        inRawBlock: this.lexer.state.inRawBlock,
        block: false,
        text: cap[0]
      };
    }
  }
  link(src) {
    const cap = this.rules.inline.link.exec(src);
    if (cap) {
      const trimmedUrl = cap[2].trim();
      if (!this.options.pedantic && /^</.test(trimmedUrl)) {
        if (!/>$/.test(trimmedUrl)) {
          return;
        }
        const rtrimSlash = rtrim(trimmedUrl.slice(0, -1), "\\");
        if ((trimmedUrl.length - rtrimSlash.length) % 2 === 0) {
          return;
        }
      } else {
        const lastParenIndex = findClosingBracket(cap[2], "()");
        if (lastParenIndex > -1) {
          const start2 = cap[0].indexOf("!") === 0 ? 5 : 4;
          const linkLen = start2 + cap[1].length + lastParenIndex;
          cap[2] = cap[2].substring(0, lastParenIndex);
          cap[0] = cap[0].substring(0, linkLen).trim();
          cap[3] = "";
        }
      }
      let href = cap[2];
      let title = "";
      if (this.options.pedantic) {
        const link3 = /^([^'"]*[^\s])\s+(['"])(.*)\2/.exec(href);
        if (link3) {
          href = link3[1];
          title = link3[3];
        }
      } else {
        title = cap[3] ? cap[3].slice(1, -1) : "";
      }
      href = href.trim();
      if (/^</.test(href)) {
        if (this.options.pedantic && !/>$/.test(trimmedUrl)) {
          href = href.slice(1);
        } else {
          href = href.slice(1, -1);
        }
      }
      return outputLink(cap, {
        href: href ? href.replace(this.rules.inline.anyPunctuation, "$1") : href,
        title: title ? title.replace(this.rules.inline.anyPunctuation, "$1") : title
      }, cap[0], this.lexer);
    }
  }
  reflink(src, links) {
    let cap;
    if ((cap = this.rules.inline.reflink.exec(src)) || (cap = this.rules.inline.nolink.exec(src))) {
      const linkString = (cap[2] || cap[1]).replace(/\s+/g, " ");
      const link3 = links[linkString.toLowerCase()];
      if (!link3) {
        const text = cap[0].charAt(0);
        return {
          type: "text",
          raw: text,
          text
        };
      }
      return outputLink(cap, link3, cap[0], this.lexer);
    }
  }
  emStrong(src, maskedSrc, prevChar = "") {
    let match = this.rules.inline.emStrongLDelim.exec(src);
    if (!match)
      return;
    if (match[3] && prevChar.match(/[\p{L}\p{N}]/u))
      return;
    const nextChar = match[1] || match[2] || "";
    if (!nextChar || !prevChar || this.rules.inline.punctuation.exec(prevChar)) {
      const lLength = [...match[0]].length - 1;
      let rDelim, rLength, delimTotal = lLength, midDelimTotal = 0;
      const endReg = match[0][0] === "*" ? this.rules.inline.emStrongRDelimAst : this.rules.inline.emStrongRDelimUnd;
      endReg.lastIndex = 0;
      maskedSrc = maskedSrc.slice(-1 * src.length + lLength);
      while ((match = endReg.exec(maskedSrc)) != null) {
        rDelim = match[1] || match[2] || match[3] || match[4] || match[5] || match[6];
        if (!rDelim)
          continue;
        rLength = [...rDelim].length;
        if (match[3] || match[4]) {
          delimTotal += rLength;
          continue;
        } else if (match[5] || match[6]) {
          if (lLength % 3 && !((lLength + rLength) % 3)) {
            midDelimTotal += rLength;
            continue;
          }
        }
        delimTotal -= rLength;
        if (delimTotal > 0)
          continue;
        rLength = Math.min(rLength, rLength + delimTotal + midDelimTotal);
        const lastCharLength = [...match[0]][0].length;
        const raw = src.slice(0, lLength + match.index + lastCharLength + rLength);
        if (Math.min(lLength, rLength) % 2) {
          const text2 = raw.slice(1, -1);
          return {
            type: "em",
            raw,
            text: text2,
            tokens: this.lexer.inlineTokens(text2)
          };
        }
        const text = raw.slice(2, -2);
        return {
          type: "strong",
          raw,
          text,
          tokens: this.lexer.inlineTokens(text)
        };
      }
    }
  }
  codespan(src) {
    const cap = this.rules.inline.code.exec(src);
    if (cap) {
      let text = cap[2].replace(/\n/g, " ");
      const hasNonSpaceChars = /[^ ]/.test(text);
      const hasSpaceCharsOnBothEnds = /^ /.test(text) && / $/.test(text);
      if (hasNonSpaceChars && hasSpaceCharsOnBothEnds) {
        text = text.substring(1, text.length - 1);
      }
      text = escape$1(text, true);
      return {
        type: "codespan",
        raw: cap[0],
        text
      };
    }
  }
  br(src) {
    const cap = this.rules.inline.br.exec(src);
    if (cap) {
      return {
        type: "br",
        raw: cap[0]
      };
    }
  }
  del(src) {
    const cap = this.rules.inline.del.exec(src);
    if (cap) {
      return {
        type: "del",
        raw: cap[0],
        text: cap[2],
        tokens: this.lexer.inlineTokens(cap[2])
      };
    }
  }
  autolink(src) {
    const cap = this.rules.inline.autolink.exec(src);
    if (cap) {
      let text, href;
      if (cap[2] === "@") {
        text = escape$1(cap[1]);
        href = "mailto:" + text;
      } else {
        text = escape$1(cap[1]);
        href = text;
      }
      return {
        type: "link",
        raw: cap[0],
        text,
        href,
        tokens: [
          {
            type: "text",
            raw: text,
            text
          }
        ]
      };
    }
  }
  url(src) {
    let cap;
    if (cap = this.rules.inline.url.exec(src)) {
      let text, href;
      if (cap[2] === "@") {
        text = escape$1(cap[0]);
        href = "mailto:" + text;
      } else {
        let prevCapZero;
        do {
          prevCapZero = cap[0];
          cap[0] = this.rules.inline._backpedal.exec(cap[0])?.[0] ?? "";
        } while (prevCapZero !== cap[0]);
        text = escape$1(cap[0]);
        if (cap[1] === "www.") {
          href = "http://" + cap[0];
        } else {
          href = cap[0];
        }
      }
      return {
        type: "link",
        raw: cap[0],
        text,
        href,
        tokens: [
          {
            type: "text",
            raw: text,
            text
          }
        ]
      };
    }
  }
  inlineText(src) {
    const cap = this.rules.inline.text.exec(src);
    if (cap) {
      let text;
      if (this.lexer.state.inRawBlock) {
        text = cap[0];
      } else {
        text = escape$1(cap[0]);
      }
      return {
        type: "text",
        raw: cap[0],
        text
      };
    }
  }
};
var newline = /^(?: *(?:\n|$))+/;
var blockCode = /^( {4}[^\n]+(?:\n(?: *(?:\n|$))*)?)+/;
var fences = /^ {0,3}(`{3,}(?=[^`\n]*(?:\n|$))|~{3,})([^\n]*)(?:\n|$)(?:|([\s\S]*?)(?:\n|$))(?: {0,3}\1[~`]* *(?=\n|$)|$)/;
var hr = /^ {0,3}((?:-[\t ]*){3,}|(?:_[ \t]*){3,}|(?:\*[ \t]*){3,})(?:\n+|$)/;
var heading = /^ {0,3}(#{1,6})(?=\s|$)(.*)(?:\n+|$)/;
var bullet = /(?:[*+-]|\d{1,9}[.)])/;
var lheading = edit(/^(?!bull |blockCode|fences|blockquote|heading|html)((?:.|\n(?!\s*?\n|bull |blockCode|fences|blockquote|heading|html))+?)\n {0,3}(=+|-+) *(?:\n+|$)/).replace(/bull/g, bullet).replace(/blockCode/g, / {4}/).replace(/fences/g, / {0,3}(?:`{3,}|~{3,})/).replace(/blockquote/g, / {0,3}>/).replace(/heading/g, / {0,3}#{1,6}/).replace(/html/g, / {0,3}<[^\n>]+>\n/).getRegex();
var _paragraph = /^([^\n]+(?:\n(?!hr|heading|lheading|blockquote|fences|list|html|table| +\n)[^\n]+)*)/;
var blockText = /^[^\n]+/;
var _blockLabel = /(?!\s*\])(?:\\.|[^\[\]\\])+/;
var def = edit(/^ {0,3}\[(label)\]: *(?:\n *)?([^<\s][^\s]*|<.*?>)(?:(?: +(?:\n *)?| *\n *)(title))? *(?:\n+|$)/).replace("label", _blockLabel).replace("title", /(?:"(?:\\"?|[^"\\])*"|'[^'\n]*(?:\n[^'\n]+)*\n?'|\([^()]*\))/).getRegex();
var list = edit(/^( {0,3}bull)([ \t][^\n]+?)?(?:\n|$)/).replace(/bull/g, bullet).getRegex();
var _tag = "address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li|link|main|menu|menuitem|meta|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|title|tr|track|ul";
var _comment = /<!--(?:-?>|[\s\S]*?(?:-->|$))/;
var html = edit("^ {0,3}(?:<(script|pre|style|textarea)[\\s>][\\s\\S]*?(?:</\\1>[^\\n]*\\n+|$)|comment[^\\n]*(\\n+|$)|<\\?[\\s\\S]*?(?:\\?>\\n*|$)|<![A-Z][\\s\\S]*?(?:>\\n*|$)|<!\\[CDATA\\[[\\s\\S]*?(?:\\]\\]>\\n*|$)|</?(tag)(?: +|\\n|/?>)[\\s\\S]*?(?:(?:\\n *)+\\n|$)|<(?!script|pre|style|textarea)([a-z][\\w-]*)(?:attribute)*? */?>(?=[ \\t]*(?:\\n|$))[\\s\\S]*?(?:(?:\\n *)+\\n|$)|</(?!script|pre|style|textarea)[a-z][\\w-]*\\s*>(?=[ \\t]*(?:\\n|$))[\\s\\S]*?(?:(?:\\n *)+\\n|$))", "i").replace("comment", _comment).replace("tag", _tag).replace("attribute", / +[a-zA-Z:_][\w.:-]*(?: *= *"[^"\n]*"| *= *'[^'\n]*'| *= *[^\s"'=<>`]+)?/).getRegex();
var paragraph = edit(_paragraph).replace("hr", hr).replace("heading", " {0,3}#{1,6}(?:\\s|$)").replace("|lheading", "").replace("|table", "").replace("blockquote", " {0,3}>").replace("fences", " {0,3}(?:`{3,}(?=[^`\\n]*\\n)|~{3,})[^\\n]*\\n").replace("list", " {0,3}(?:[*+-]|1[.)]) ").replace("html", "</?(?:tag)(?: +|\\n|/?>)|<(?:script|pre|style|textarea|!--)").replace("tag", _tag).getRegex();
var blockquote = edit(/^( {0,3}> ?(paragraph|[^\n]*)(?:\n|$))+/).replace("paragraph", paragraph).getRegex();
var blockNormal = {
  blockquote,
  code: blockCode,
  def,
  fences,
  heading,
  hr,
  html,
  lheading,
  list,
  newline,
  paragraph,
  table: noopTest,
  text: blockText
};
var gfmTable = edit("^ *([^\\n ].*)\\n {0,3}((?:\\| *)?:?-+:? *(?:\\| *:?-+:? *)*(?:\\| *)?)(?:\\n((?:(?! *\\n|hr|heading|blockquote|code|fences|list|html).*(?:\\n|$))*)\\n*|$)").replace("hr", hr).replace("heading", " {0,3}#{1,6}(?:\\s|$)").replace("blockquote", " {0,3}>").replace("code", " {4}[^\\n]").replace("fences", " {0,3}(?:`{3,}(?=[^`\\n]*\\n)|~{3,})[^\\n]*\\n").replace("list", " {0,3}(?:[*+-]|1[.)]) ").replace("html", "</?(?:tag)(?: +|\\n|/?>)|<(?:script|pre|style|textarea|!--)").replace("tag", _tag).getRegex();
var blockGfm = {
  ...blockNormal,
  table: gfmTable,
  paragraph: edit(_paragraph).replace("hr", hr).replace("heading", " {0,3}#{1,6}(?:\\s|$)").replace("|lheading", "").replace("table", gfmTable).replace("blockquote", " {0,3}>").replace("fences", " {0,3}(?:`{3,}(?=[^`\\n]*\\n)|~{3,})[^\\n]*\\n").replace("list", " {0,3}(?:[*+-]|1[.)]) ").replace("html", "</?(?:tag)(?: +|\\n|/?>)|<(?:script|pre|style|textarea|!--)").replace("tag", _tag).getRegex()
};
var blockPedantic = {
  ...blockNormal,
  html: edit(`^ *(?:comment *(?:\\n|\\s*$)|<(tag)[\\s\\S]+?</\\1> *(?:\\n{2,}|\\s*$)|<tag(?:"[^"]*"|'[^']*'|\\s[^'"/>\\s]*)*?/?> *(?:\\n{2,}|\\s*$))`).replace("comment", _comment).replace(/tag/g, "(?!(?:a|em|strong|small|s|cite|q|dfn|abbr|data|time|code|var|samp|kbd|sub|sup|i|b|u|mark|ruby|rt|rp|bdi|bdo|span|br|wbr|ins|del|img)\\b)\\w+(?!:|[^\\w\\s@]*@)\\b").getRegex(),
  def: /^ *\[([^\]]+)\]: *<?([^\s>]+)>?(?: +(["(][^\n]+[")]))? *(?:\n+|$)/,
  heading: /^(#{1,6})(.*)(?:\n+|$)/,
  fences: noopTest,
  // fences not supported
  lheading: /^(.+?)\n {0,3}(=+|-+) *(?:\n+|$)/,
  paragraph: edit(_paragraph).replace("hr", hr).replace("heading", " *#{1,6} *[^\n]").replace("lheading", lheading).replace("|table", "").replace("blockquote", " {0,3}>").replace("|fences", "").replace("|list", "").replace("|html", "").replace("|tag", "").getRegex()
};
var escape = /^\\([!"#$%&'()*+,\-./:;<=>?@\[\]\\^_`{|}~])/;
var inlineCode = /^(`+)([^`]|[^`][\s\S]*?[^`])\1(?!`)/;
var br = /^( {2,}|\\)\n(?!\s*$)/;
var inlineText = /^(`+|[^`])(?:(?= {2,}\n)|[\s\S]*?(?:(?=[\\<!\[`*_]|\b_|$)|[^ ](?= {2,}\n)))/;
var _punctuation = "\\p{P}\\p{S}";
var punctuation = edit(/^((?![*_])[\spunctuation])/, "u").replace(/punctuation/g, _punctuation).getRegex();
var blockSkip = /\[[^[\]]*?\]\([^\(\)]*?\)|`[^`]*?`|<[^<>]*?>/g;
var emStrongLDelim = edit(/^(?:\*+(?:((?!\*)[punct])|[^\s*]))|^_+(?:((?!_)[punct])|([^\s_]))/, "u").replace(/punct/g, _punctuation).getRegex();
var emStrongRDelimAst = edit("^[^_*]*?__[^_*]*?\\*[^_*]*?(?=__)|[^*]+(?=[^*])|(?!\\*)[punct](\\*+)(?=[\\s]|$)|[^punct\\s](\\*+)(?!\\*)(?=[punct\\s]|$)|(?!\\*)[punct\\s](\\*+)(?=[^punct\\s])|[\\s](\\*+)(?!\\*)(?=[punct])|(?!\\*)[punct](\\*+)(?!\\*)(?=[punct])|[^punct\\s](\\*+)(?=[^punct\\s])", "gu").replace(/punct/g, _punctuation).getRegex();
var emStrongRDelimUnd = edit("^[^_*]*?\\*\\*[^_*]*?_[^_*]*?(?=\\*\\*)|[^_]+(?=[^_])|(?!_)[punct](_+)(?=[\\s]|$)|[^punct\\s](_+)(?!_)(?=[punct\\s]|$)|(?!_)[punct\\s](_+)(?=[^punct\\s])|[\\s](_+)(?!_)(?=[punct])|(?!_)[punct](_+)(?!_)(?=[punct])", "gu").replace(/punct/g, _punctuation).getRegex();
var anyPunctuation = edit(/\\([punct])/, "gu").replace(/punct/g, _punctuation).getRegex();
var autolink = edit(/^<(scheme:[^\s\x00-\x1f<>]*|email)>/).replace("scheme", /[a-zA-Z][a-zA-Z0-9+.-]{1,31}/).replace("email", /[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+(@)[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+(?![-_])/).getRegex();
var _inlineComment = edit(_comment).replace("(?:-->|$)", "-->").getRegex();
var tag = edit("^comment|^</[a-zA-Z][\\w:-]*\\s*>|^<[a-zA-Z][\\w-]*(?:attribute)*?\\s*/?>|^<\\?[\\s\\S]*?\\?>|^<![a-zA-Z]+\\s[\\s\\S]*?>|^<!\\[CDATA\\[[\\s\\S]*?\\]\\]>").replace("comment", _inlineComment).replace("attribute", /\s+[a-zA-Z:_][\w.:-]*(?:\s*=\s*"[^"]*"|\s*=\s*'[^']*'|\s*=\s*[^\s"'=<>`]+)?/).getRegex();
var _inlineLabel = /(?:\[(?:\\.|[^\[\]\\])*\]|\\.|`[^`]*`|[^\[\]\\`])*?/;
var link = edit(/^!?\[(label)\]\(\s*(href)(?:\s+(title))?\s*\)/).replace("label", _inlineLabel).replace("href", /<(?:\\.|[^\n<>\\])+>|[^\s\x00-\x1f]*/).replace("title", /"(?:\\"?|[^"\\])*"|'(?:\\'?|[^'\\])*'|\((?:\\\)?|[^)\\])*\)/).getRegex();
var reflink = edit(/^!?\[(label)\]\[(ref)\]/).replace("label", _inlineLabel).replace("ref", _blockLabel).getRegex();
var nolink = edit(/^!?\[(ref)\](?:\[\])?/).replace("ref", _blockLabel).getRegex();
var reflinkSearch = edit("reflink|nolink(?!\\()", "g").replace("reflink", reflink).replace("nolink", nolink).getRegex();
var inlineNormal = {
  _backpedal: noopTest,
  // only used for GFM url
  anyPunctuation,
  autolink,
  blockSkip,
  br,
  code: inlineCode,
  del: noopTest,
  emStrongLDelim,
  emStrongRDelimAst,
  emStrongRDelimUnd,
  escape,
  link,
  nolink,
  punctuation,
  reflink,
  reflinkSearch,
  tag,
  text: inlineText,
  url: noopTest
};
var inlinePedantic = {
  ...inlineNormal,
  link: edit(/^!?\[(label)\]\((.*?)\)/).replace("label", _inlineLabel).getRegex(),
  reflink: edit(/^!?\[(label)\]\s*\[([^\]]*)\]/).replace("label", _inlineLabel).getRegex()
};
var inlineGfm = {
  ...inlineNormal,
  escape: edit(escape).replace("])", "~|])").getRegex(),
  url: edit(/^((?:ftp|https?):\/\/|www\.)(?:[a-zA-Z0-9\-]+\.?)+[^\s<]*|^email/, "i").replace("email", /[A-Za-z0-9._+-]+(@)[a-zA-Z0-9-_]+(?:\.[a-zA-Z0-9-_]*[a-zA-Z0-9])+(?![-_])/).getRegex(),
  _backpedal: /(?:[^?!.,:;*_'"~()&]+|\([^)]*\)|&(?![a-zA-Z0-9]+;$)|[?!.,:;*_'"~)]+(?!$))+/,
  del: /^(~~?)(?=[^\s~])([\s\S]*?[^\s~])\1(?=[^~]|$)/,
  text: /^([`~]+|[^`~])(?:(?= {2,}\n)|(?=[a-zA-Z0-9.!#$%&'*+\/=?_`{\|}~-]+@)|[\s\S]*?(?:(?=[\\<!\[`*~_]|\b_|https?:\/\/|ftp:\/\/|www\.|$)|[^ ](?= {2,}\n)|[^a-zA-Z0-9.!#$%&'*+\/=?_`{\|}~-](?=[a-zA-Z0-9.!#$%&'*+\/=?_`{\|}~-]+@)))/
};
var inlineBreaks = {
  ...inlineGfm,
  br: edit(br).replace("{2,}", "*").getRegex(),
  text: edit(inlineGfm.text).replace("\\b_", "\\b_| {2,}\\n").replace(/\{2,\}/g, "*").getRegex()
};
var block = {
  normal: blockNormal,
  gfm: blockGfm,
  pedantic: blockPedantic
};
var inline = {
  normal: inlineNormal,
  gfm: inlineGfm,
  breaks: inlineBreaks,
  pedantic: inlinePedantic
};
var _Lexer = class __Lexer {
  tokens;
  options;
  state;
  tokenizer;
  inlineQueue;
  constructor(options2) {
    this.tokens = [];
    this.tokens.links = /* @__PURE__ */ Object.create(null);
    this.options = options2 || _defaults;
    this.options.tokenizer = this.options.tokenizer || new _Tokenizer();
    this.tokenizer = this.options.tokenizer;
    this.tokenizer.options = this.options;
    this.tokenizer.lexer = this;
    this.inlineQueue = [];
    this.state = {
      inLink: false,
      inRawBlock: false,
      top: true
    };
    const rules = {
      block: block.normal,
      inline: inline.normal
    };
    if (this.options.pedantic) {
      rules.block = block.pedantic;
      rules.inline = inline.pedantic;
    } else if (this.options.gfm) {
      rules.block = block.gfm;
      if (this.options.breaks) {
        rules.inline = inline.breaks;
      } else {
        rules.inline = inline.gfm;
      }
    }
    this.tokenizer.rules = rules;
  }
  /**
   * Expose Rules
   */
  static get rules() {
    return {
      block,
      inline
    };
  }
  /**
   * Static Lex Method
   */
  static lex(src, options2) {
    const lexer2 = new __Lexer(options2);
    return lexer2.lex(src);
  }
  /**
   * Static Lex Inline Method
   */
  static lexInline(src, options2) {
    const lexer2 = new __Lexer(options2);
    return lexer2.inlineTokens(src);
  }
  /**
   * Preprocessing
   */
  lex(src) {
    src = src.replace(/\r\n|\r/g, "\n");
    this.blockTokens(src, this.tokens);
    for (let i = 0; i < this.inlineQueue.length; i++) {
      const next = this.inlineQueue[i];
      this.inlineTokens(next.src, next.tokens);
    }
    this.inlineQueue = [];
    return this.tokens;
  }
  blockTokens(src, tokens = []) {
    if (this.options.pedantic) {
      src = src.replace(/\t/g, "    ").replace(/^ +$/gm, "");
    } else {
      src = src.replace(/^( *)(\t+)/gm, (_, leading, tabs) => {
        return leading + "    ".repeat(tabs.length);
      });
    }
    let token;
    let lastToken;
    let cutSrc;
    let lastParagraphClipped;
    while (src) {
      if (this.options.extensions && this.options.extensions.block && this.options.extensions.block.some((extTokenizer) => {
        if (token = extTokenizer.call({ lexer: this }, src, tokens)) {
          src = src.substring(token.raw.length);
          tokens.push(token);
          return true;
        }
        return false;
      })) {
        continue;
      }
      if (token = this.tokenizer.space(src)) {
        src = src.substring(token.raw.length);
        if (token.raw.length === 1 && tokens.length > 0) {
          tokens[tokens.length - 1].raw += "\n";
        } else {
          tokens.push(token);
        }
        continue;
      }
      if (token = this.tokenizer.code(src)) {
        src = src.substring(token.raw.length);
        lastToken = tokens[tokens.length - 1];
        if (lastToken && (lastToken.type === "paragraph" || lastToken.type === "text")) {
          lastToken.raw += "\n" + token.raw;
          lastToken.text += "\n" + token.text;
          this.inlineQueue[this.inlineQueue.length - 1].src = lastToken.text;
        } else {
          tokens.push(token);
        }
        continue;
      }
      if (token = this.tokenizer.fences(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.heading(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.hr(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.blockquote(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.list(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.html(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.def(src)) {
        src = src.substring(token.raw.length);
        lastToken = tokens[tokens.length - 1];
        if (lastToken && (lastToken.type === "paragraph" || lastToken.type === "text")) {
          lastToken.raw += "\n" + token.raw;
          lastToken.text += "\n" + token.raw;
          this.inlineQueue[this.inlineQueue.length - 1].src = lastToken.text;
        } else if (!this.tokens.links[token.tag]) {
          this.tokens.links[token.tag] = {
            href: token.href,
            title: token.title
          };
        }
        continue;
      }
      if (token = this.tokenizer.table(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.lheading(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      cutSrc = src;
      if (this.options.extensions && this.options.extensions.startBlock) {
        let startIndex = Infinity;
        const tempSrc = src.slice(1);
        let tempStart;
        this.options.extensions.startBlock.forEach((getStartIndex) => {
          tempStart = getStartIndex.call({ lexer: this }, tempSrc);
          if (typeof tempStart === "number" && tempStart >= 0) {
            startIndex = Math.min(startIndex, tempStart);
          }
        });
        if (startIndex < Infinity && startIndex >= 0) {
          cutSrc = src.substring(0, startIndex + 1);
        }
      }
      if (this.state.top && (token = this.tokenizer.paragraph(cutSrc))) {
        lastToken = tokens[tokens.length - 1];
        if (lastParagraphClipped && lastToken.type === "paragraph") {
          lastToken.raw += "\n" + token.raw;
          lastToken.text += "\n" + token.text;
          this.inlineQueue.pop();
          this.inlineQueue[this.inlineQueue.length - 1].src = lastToken.text;
        } else {
          tokens.push(token);
        }
        lastParagraphClipped = cutSrc.length !== src.length;
        src = src.substring(token.raw.length);
        continue;
      }
      if (token = this.tokenizer.text(src)) {
        src = src.substring(token.raw.length);
        lastToken = tokens[tokens.length - 1];
        if (lastToken && lastToken.type === "text") {
          lastToken.raw += "\n" + token.raw;
          lastToken.text += "\n" + token.text;
          this.inlineQueue.pop();
          this.inlineQueue[this.inlineQueue.length - 1].src = lastToken.text;
        } else {
          tokens.push(token);
        }
        continue;
      }
      if (src) {
        const errMsg = "Infinite loop on byte: " + src.charCodeAt(0);
        if (this.options.silent) {
          console.error(errMsg);
          break;
        } else {
          throw new Error(errMsg);
        }
      }
    }
    this.state.top = true;
    return tokens;
  }
  inline(src, tokens = []) {
    this.inlineQueue.push({ src, tokens });
    return tokens;
  }
  /**
   * Lexing/Compiling
   */
  inlineTokens(src, tokens = []) {
    let token, lastToken, cutSrc;
    let maskedSrc = src;
    let match;
    let keepPrevChar, prevChar;
    if (this.tokens.links) {
      const links = Object.keys(this.tokens.links);
      if (links.length > 0) {
        while ((match = this.tokenizer.rules.inline.reflinkSearch.exec(maskedSrc)) != null) {
          if (links.includes(match[0].slice(match[0].lastIndexOf("[") + 1, -1))) {
            maskedSrc = maskedSrc.slice(0, match.index) + "[" + "a".repeat(match[0].length - 2) + "]" + maskedSrc.slice(this.tokenizer.rules.inline.reflinkSearch.lastIndex);
          }
        }
      }
    }
    while ((match = this.tokenizer.rules.inline.blockSkip.exec(maskedSrc)) != null) {
      maskedSrc = maskedSrc.slice(0, match.index) + "[" + "a".repeat(match[0].length - 2) + "]" + maskedSrc.slice(this.tokenizer.rules.inline.blockSkip.lastIndex);
    }
    while ((match = this.tokenizer.rules.inline.anyPunctuation.exec(maskedSrc)) != null) {
      maskedSrc = maskedSrc.slice(0, match.index) + "++" + maskedSrc.slice(this.tokenizer.rules.inline.anyPunctuation.lastIndex);
    }
    while (src) {
      if (!keepPrevChar) {
        prevChar = "";
      }
      keepPrevChar = false;
      if (this.options.extensions && this.options.extensions.inline && this.options.extensions.inline.some((extTokenizer) => {
        if (token = extTokenizer.call({ lexer: this }, src, tokens)) {
          src = src.substring(token.raw.length);
          tokens.push(token);
          return true;
        }
        return false;
      })) {
        continue;
      }
      if (token = this.tokenizer.escape(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.tag(src)) {
        src = src.substring(token.raw.length);
        lastToken = tokens[tokens.length - 1];
        if (lastToken && token.type === "text" && lastToken.type === "text") {
          lastToken.raw += token.raw;
          lastToken.text += token.text;
        } else {
          tokens.push(token);
        }
        continue;
      }
      if (token = this.tokenizer.link(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.reflink(src, this.tokens.links)) {
        src = src.substring(token.raw.length);
        lastToken = tokens[tokens.length - 1];
        if (lastToken && token.type === "text" && lastToken.type === "text") {
          lastToken.raw += token.raw;
          lastToken.text += token.text;
        } else {
          tokens.push(token);
        }
        continue;
      }
      if (token = this.tokenizer.emStrong(src, maskedSrc, prevChar)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.codespan(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.br(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.del(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (token = this.tokenizer.autolink(src)) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      if (!this.state.inLink && (token = this.tokenizer.url(src))) {
        src = src.substring(token.raw.length);
        tokens.push(token);
        continue;
      }
      cutSrc = src;
      if (this.options.extensions && this.options.extensions.startInline) {
        let startIndex = Infinity;
        const tempSrc = src.slice(1);
        let tempStart;
        this.options.extensions.startInline.forEach((getStartIndex) => {
          tempStart = getStartIndex.call({ lexer: this }, tempSrc);
          if (typeof tempStart === "number" && tempStart >= 0) {
            startIndex = Math.min(startIndex, tempStart);
          }
        });
        if (startIndex < Infinity && startIndex >= 0) {
          cutSrc = src.substring(0, startIndex + 1);
        }
      }
      if (token = this.tokenizer.inlineText(cutSrc)) {
        src = src.substring(token.raw.length);
        if (token.raw.slice(-1) !== "_") {
          prevChar = token.raw.slice(-1);
        }
        keepPrevChar = true;
        lastToken = tokens[tokens.length - 1];
        if (lastToken && lastToken.type === "text") {
          lastToken.raw += token.raw;
          lastToken.text += token.text;
        } else {
          tokens.push(token);
        }
        continue;
      }
      if (src) {
        const errMsg = "Infinite loop on byte: " + src.charCodeAt(0);
        if (this.options.silent) {
          console.error(errMsg);
          break;
        } else {
          throw new Error(errMsg);
        }
      }
    }
    return tokens;
  }
};
var _Renderer = class {
  options;
  constructor(options2) {
    this.options = options2 || _defaults;
  }
  code(code, infostring, escaped) {
    const lang = (infostring || "").match(/^\S*/)?.[0];
    code = code.replace(/\n$/, "") + "\n";
    if (!lang) {
      return "<pre><code>" + (escaped ? code : escape$1(code, true)) + "</code></pre>\n";
    }
    return '<pre><code class="language-' + escape$1(lang) + '">' + (escaped ? code : escape$1(code, true)) + "</code></pre>\n";
  }
  blockquote(quote) {
    return `<blockquote>
${quote}</blockquote>
`;
  }
  html(html2, block2) {
    return html2;
  }
  heading(text, level, raw) {
    return `<h${level}>${text}</h${level}>
`;
  }
  hr() {
    return "<hr>\n";
  }
  list(body, ordered, start2) {
    const type = ordered ? "ol" : "ul";
    const startatt = ordered && start2 !== 1 ? ' start="' + start2 + '"' : "";
    return "<" + type + startatt + ">\n" + body + "</" + type + ">\n";
  }
  listitem(text, task, checked) {
    return `<li>${text}</li>
`;
  }
  checkbox(checked) {
    return "<input " + (checked ? 'checked="" ' : "") + 'disabled="" type="checkbox">';
  }
  paragraph(text) {
    return `<p>${text}</p>
`;
  }
  table(header, body) {
    if (body)
      body = `<tbody>${body}</tbody>`;
    return "<table>\n<thead>\n" + header + "</thead>\n" + body + "</table>\n";
  }
  tablerow(content) {
    return `<tr>
${content}</tr>
`;
  }
  tablecell(content, flags) {
    const type = flags.header ? "th" : "td";
    const tag2 = flags.align ? `<${type} align="${flags.align}">` : `<${type}>`;
    return tag2 + content + `</${type}>
`;
  }
  /**
   * span level renderer
   */
  strong(text) {
    return `<strong>${text}</strong>`;
  }
  em(text) {
    return `<em>${text}</em>`;
  }
  codespan(text) {
    return `<code>${text}</code>`;
  }
  br() {
    return "<br>";
  }
  del(text) {
    return `<del>${text}</del>`;
  }
  link(href, title, text) {
    const cleanHref = cleanUrl(href);
    if (cleanHref === null) {
      return text;
    }
    href = cleanHref;
    let out = '<a href="' + href + '"';
    if (title) {
      out += ' title="' + title + '"';
    }
    out += ">" + text + "</a>";
    return out;
  }
  image(href, title, text) {
    const cleanHref = cleanUrl(href);
    if (cleanHref === null) {
      return text;
    }
    href = cleanHref;
    let out = `<img src="${href}" alt="${text}"`;
    if (title) {
      out += ` title="${title}"`;
    }
    out += ">";
    return out;
  }
  text(text) {
    return text;
  }
};
var _TextRenderer = class {
  // no need for block level renderers
  strong(text) {
    return text;
  }
  em(text) {
    return text;
  }
  codespan(text) {
    return text;
  }
  del(text) {
    return text;
  }
  html(text) {
    return text;
  }
  text(text) {
    return text;
  }
  link(href, title, text) {
    return "" + text;
  }
  image(href, title, text) {
    return "" + text;
  }
  br() {
    return "";
  }
};
var _Parser = class __Parser {
  options;
  renderer;
  textRenderer;
  constructor(options2) {
    this.options = options2 || _defaults;
    this.options.renderer = this.options.renderer || new _Renderer();
    this.renderer = this.options.renderer;
    this.renderer.options = this.options;
    this.textRenderer = new _TextRenderer();
  }
  /**
   * Static Parse Method
   */
  static parse(tokens, options2) {
    const parser3 = new __Parser(options2);
    return parser3.parse(tokens);
  }
  /**
   * Static Parse Inline Method
   */
  static parseInline(tokens, options2) {
    const parser3 = new __Parser(options2);
    return parser3.parseInline(tokens);
  }
  /**
   * Parse Loop
   */
  parse(tokens, top = true) {
    let out = "";
    for (let i = 0; i < tokens.length; i++) {
      const token = tokens[i];
      if (this.options.extensions && this.options.extensions.renderers && this.options.extensions.renderers[token.type]) {
        const genericToken = token;
        const ret = this.options.extensions.renderers[genericToken.type].call({ parser: this }, genericToken);
        if (ret !== false || !["space", "hr", "heading", "code", "table", "blockquote", "list", "html", "paragraph", "text"].includes(genericToken.type)) {
          out += ret || "";
          continue;
        }
      }
      switch (token.type) {
        case "space": {
          continue;
        }
        case "hr": {
          out += this.renderer.hr();
          continue;
        }
        case "heading": {
          const headingToken = token;
          out += this.renderer.heading(this.parseInline(headingToken.tokens), headingToken.depth, unescape(this.parseInline(headingToken.tokens, this.textRenderer)));
          continue;
        }
        case "code": {
          const codeToken = token;
          out += this.renderer.code(codeToken.text, codeToken.lang, !!codeToken.escaped);
          continue;
        }
        case "table": {
          const tableToken = token;
          let header = "";
          let cell = "";
          for (let j = 0; j < tableToken.header.length; j++) {
            cell += this.renderer.tablecell(this.parseInline(tableToken.header[j].tokens), { header: true, align: tableToken.align[j] });
          }
          header += this.renderer.tablerow(cell);
          let body = "";
          for (let j = 0; j < tableToken.rows.length; j++) {
            const row = tableToken.rows[j];
            cell = "";
            for (let k = 0; k < row.length; k++) {
              cell += this.renderer.tablecell(this.parseInline(row[k].tokens), { header: false, align: tableToken.align[k] });
            }
            body += this.renderer.tablerow(cell);
          }
          out += this.renderer.table(header, body);
          continue;
        }
        case "blockquote": {
          const blockquoteToken = token;
          const body = this.parse(blockquoteToken.tokens);
          out += this.renderer.blockquote(body);
          continue;
        }
        case "list": {
          const listToken = token;
          const ordered = listToken.ordered;
          const start2 = listToken.start;
          const loose = listToken.loose;
          let body = "";
          for (let j = 0; j < listToken.items.length; j++) {
            const item = listToken.items[j];
            const checked = item.checked;
            const task = item.task;
            let itemBody = "";
            if (item.task) {
              const checkbox = this.renderer.checkbox(!!checked);
              if (loose) {
                if (item.tokens.length > 0 && item.tokens[0].type === "paragraph") {
                  item.tokens[0].text = checkbox + " " + item.tokens[0].text;
                  if (item.tokens[0].tokens && item.tokens[0].tokens.length > 0 && item.tokens[0].tokens[0].type === "text") {
                    item.tokens[0].tokens[0].text = checkbox + " " + item.tokens[0].tokens[0].text;
                  }
                } else {
                  item.tokens.unshift({
                    type: "text",
                    text: checkbox + " "
                  });
                }
              } else {
                itemBody += checkbox + " ";
              }
            }
            itemBody += this.parse(item.tokens, loose);
            body += this.renderer.listitem(itemBody, task, !!checked);
          }
          out += this.renderer.list(body, ordered, start2);
          continue;
        }
        case "html": {
          const htmlToken = token;
          out += this.renderer.html(htmlToken.text, htmlToken.block);
          continue;
        }
        case "paragraph": {
          const paragraphToken = token;
          out += this.renderer.paragraph(this.parseInline(paragraphToken.tokens));
          continue;
        }
        case "text": {
          let textToken = token;
          let body = textToken.tokens ? this.parseInline(textToken.tokens) : textToken.text;
          while (i + 1 < tokens.length && tokens[i + 1].type === "text") {
            textToken = tokens[++i];
            body += "\n" + (textToken.tokens ? this.parseInline(textToken.tokens) : textToken.text);
          }
          out += top ? this.renderer.paragraph(body) : body;
          continue;
        }
        default: {
          const errMsg = 'Token with "' + token.type + '" type was not found.';
          if (this.options.silent) {
            console.error(errMsg);
            return "";
          } else {
            throw new Error(errMsg);
          }
        }
      }
    }
    return out;
  }
  /**
   * Parse Inline Tokens
   */
  parseInline(tokens, renderer) {
    renderer = renderer || this.renderer;
    let out = "";
    for (let i = 0; i < tokens.length; i++) {
      const token = tokens[i];
      if (this.options.extensions && this.options.extensions.renderers && this.options.extensions.renderers[token.type]) {
        const ret = this.options.extensions.renderers[token.type].call({ parser: this }, token);
        if (ret !== false || !["escape", "html", "link", "image", "strong", "em", "codespan", "br", "del", "text"].includes(token.type)) {
          out += ret || "";
          continue;
        }
      }
      switch (token.type) {
        case "escape": {
          const escapeToken = token;
          out += renderer.text(escapeToken.text);
          break;
        }
        case "html": {
          const tagToken = token;
          out += renderer.html(tagToken.text);
          break;
        }
        case "link": {
          const linkToken = token;
          out += renderer.link(linkToken.href, linkToken.title, this.parseInline(linkToken.tokens, renderer));
          break;
        }
        case "image": {
          const imageToken = token;
          out += renderer.image(imageToken.href, imageToken.title, imageToken.text);
          break;
        }
        case "strong": {
          const strongToken = token;
          out += renderer.strong(this.parseInline(strongToken.tokens, renderer));
          break;
        }
        case "em": {
          const emToken = token;
          out += renderer.em(this.parseInline(emToken.tokens, renderer));
          break;
        }
        case "codespan": {
          const codespanToken = token;
          out += renderer.codespan(codespanToken.text);
          break;
        }
        case "br": {
          out += renderer.br();
          break;
        }
        case "del": {
          const delToken = token;
          out += renderer.del(this.parseInline(delToken.tokens, renderer));
          break;
        }
        case "text": {
          const textToken = token;
          out += renderer.text(textToken.text);
          break;
        }
        default: {
          const errMsg = 'Token with "' + token.type + '" type was not found.';
          if (this.options.silent) {
            console.error(errMsg);
            return "";
          } else {
            throw new Error(errMsg);
          }
        }
      }
    }
    return out;
  }
};
var _Hooks = class {
  options;
  constructor(options2) {
    this.options = options2 || _defaults;
  }
  static passThroughHooks = /* @__PURE__ */ new Set([
    "preprocess",
    "postprocess",
    "processAllTokens"
  ]);
  /**
   * Process markdown before marked
   */
  preprocess(markdown) {
    return markdown;
  }
  /**
   * Process HTML after marked is finished
   */
  postprocess(html2) {
    return html2;
  }
  /**
   * Process all tokens before walk tokens
   */
  processAllTokens(tokens) {
    return tokens;
  }
};
var Marked = class {
  defaults = _getDefaults();
  options = this.setOptions;
  parse = this.#parseMarkdown(_Lexer.lex, _Parser.parse);
  parseInline = this.#parseMarkdown(_Lexer.lexInline, _Parser.parseInline);
  Parser = _Parser;
  Renderer = _Renderer;
  TextRenderer = _TextRenderer;
  Lexer = _Lexer;
  Tokenizer = _Tokenizer;
  Hooks = _Hooks;
  constructor(...args) {
    this.use(...args);
  }
  /**
   * Run callback for every token
   */
  walkTokens(tokens, callback) {
    let values = [];
    for (const token of tokens) {
      values = values.concat(callback.call(this, token));
      switch (token.type) {
        case "table": {
          const tableToken = token;
          for (const cell of tableToken.header) {
            values = values.concat(this.walkTokens(cell.tokens, callback));
          }
          for (const row of tableToken.rows) {
            for (const cell of row) {
              values = values.concat(this.walkTokens(cell.tokens, callback));
            }
          }
          break;
        }
        case "list": {
          const listToken = token;
          values = values.concat(this.walkTokens(listToken.items, callback));
          break;
        }
        default: {
          const genericToken = token;
          if (this.defaults.extensions?.childTokens?.[genericToken.type]) {
            this.defaults.extensions.childTokens[genericToken.type].forEach((childTokens) => {
              const tokens2 = genericToken[childTokens].flat(Infinity);
              values = values.concat(this.walkTokens(tokens2, callback));
            });
          } else if (genericToken.tokens) {
            values = values.concat(this.walkTokens(genericToken.tokens, callback));
          }
        }
      }
    }
    return values;
  }
  use(...args) {
    const extensions = this.defaults.extensions || { renderers: {}, childTokens: {} };
    args.forEach((pack) => {
      const opts = { ...pack };
      opts.async = this.defaults.async || opts.async || false;
      if (pack.extensions) {
        pack.extensions.forEach((ext) => {
          if (!ext.name) {
            throw new Error("extension name required");
          }
          if ("renderer" in ext) {
            const prevRenderer = extensions.renderers[ext.name];
            if (prevRenderer) {
              extensions.renderers[ext.name] = function(...args2) {
                let ret = ext.renderer.apply(this, args2);
                if (ret === false) {
                  ret = prevRenderer.apply(this, args2);
                }
                return ret;
              };
            } else {
              extensions.renderers[ext.name] = ext.renderer;
            }
          }
          if ("tokenizer" in ext) {
            if (!ext.level || ext.level !== "block" && ext.level !== "inline") {
              throw new Error("extension level must be 'block' or 'inline'");
            }
            const extLevel = extensions[ext.level];
            if (extLevel) {
              extLevel.unshift(ext.tokenizer);
            } else {
              extensions[ext.level] = [ext.tokenizer];
            }
            if (ext.start) {
              if (ext.level === "block") {
                if (extensions.startBlock) {
                  extensions.startBlock.push(ext.start);
                } else {
                  extensions.startBlock = [ext.start];
                }
              } else if (ext.level === "inline") {
                if (extensions.startInline) {
                  extensions.startInline.push(ext.start);
                } else {
                  extensions.startInline = [ext.start];
                }
              }
            }
          }
          if ("childTokens" in ext && ext.childTokens) {
            extensions.childTokens[ext.name] = ext.childTokens;
          }
        });
        opts.extensions = extensions;
      }
      if (pack.renderer) {
        const renderer = this.defaults.renderer || new _Renderer(this.defaults);
        for (const prop in pack.renderer) {
          if (!(prop in renderer)) {
            throw new Error(`renderer '${prop}' does not exist`);
          }
          if (prop === "options") {
            continue;
          }
          const rendererProp = prop;
          const rendererFunc = pack.renderer[rendererProp];
          const prevRenderer = renderer[rendererProp];
          renderer[rendererProp] = (...args2) => {
            let ret = rendererFunc.apply(renderer, args2);
            if (ret === false) {
              ret = prevRenderer.apply(renderer, args2);
            }
            return ret || "";
          };
        }
        opts.renderer = renderer;
      }
      if (pack.tokenizer) {
        const tokenizer = this.defaults.tokenizer || new _Tokenizer(this.defaults);
        for (const prop in pack.tokenizer) {
          if (!(prop in tokenizer)) {
            throw new Error(`tokenizer '${prop}' does not exist`);
          }
          if (["options", "rules", "lexer"].includes(prop)) {
            continue;
          }
          const tokenizerProp = prop;
          const tokenizerFunc = pack.tokenizer[tokenizerProp];
          const prevTokenizer = tokenizer[tokenizerProp];
          tokenizer[tokenizerProp] = (...args2) => {
            let ret = tokenizerFunc.apply(tokenizer, args2);
            if (ret === false) {
              ret = prevTokenizer.apply(tokenizer, args2);
            }
            return ret;
          };
        }
        opts.tokenizer = tokenizer;
      }
      if (pack.hooks) {
        const hooks = this.defaults.hooks || new _Hooks();
        for (const prop in pack.hooks) {
          if (!(prop in hooks)) {
            throw new Error(`hook '${prop}' does not exist`);
          }
          if (prop === "options") {
            continue;
          }
          const hooksProp = prop;
          const hooksFunc = pack.hooks[hooksProp];
          const prevHook = hooks[hooksProp];
          if (_Hooks.passThroughHooks.has(prop)) {
            hooks[hooksProp] = (arg) => {
              if (this.defaults.async) {
                return Promise.resolve(hooksFunc.call(hooks, arg)).then((ret2) => {
                  return prevHook.call(hooks, ret2);
                });
              }
              const ret = hooksFunc.call(hooks, arg);
              return prevHook.call(hooks, ret);
            };
          } else {
            hooks[hooksProp] = (...args2) => {
              let ret = hooksFunc.apply(hooks, args2);
              if (ret === false) {
                ret = prevHook.apply(hooks, args2);
              }
              return ret;
            };
          }
        }
        opts.hooks = hooks;
      }
      if (pack.walkTokens) {
        const walkTokens2 = this.defaults.walkTokens;
        const packWalktokens = pack.walkTokens;
        opts.walkTokens = function(token) {
          let values = [];
          values.push(packWalktokens.call(this, token));
          if (walkTokens2) {
            values = values.concat(walkTokens2.call(this, token));
          }
          return values;
        };
      }
      this.defaults = { ...this.defaults, ...opts };
    });
    return this;
  }
  setOptions(opt) {
    this.defaults = { ...this.defaults, ...opt };
    return this;
  }
  lexer(src, options2) {
    return _Lexer.lex(src, options2 ?? this.defaults);
  }
  parser(tokens, options2) {
    return _Parser.parse(tokens, options2 ?? this.defaults);
  }
  #parseMarkdown(lexer2, parser3) {
    return (src, options2) => {
      const origOpt = { ...options2 };
      const opt = { ...this.defaults, ...origOpt };
      if (this.defaults.async === true && origOpt.async === false) {
        if (!opt.silent) {
          console.warn("marked(): The async option was set to true by an extension. The async: false option sent to parse will be ignored.");
        }
        opt.async = true;
      }
      const throwError = this.#onError(!!opt.silent, !!opt.async);
      if (typeof src === "undefined" || src === null) {
        return throwError(new Error("marked(): input parameter is undefined or null"));
      }
      if (typeof src !== "string") {
        return throwError(new Error("marked(): input parameter is of type " + Object.prototype.toString.call(src) + ", string expected"));
      }
      if (opt.hooks) {
        opt.hooks.options = opt;
      }
      if (opt.async) {
        return Promise.resolve(opt.hooks ? opt.hooks.preprocess(src) : src).then((src2) => lexer2(src2, opt)).then((tokens) => opt.hooks ? opt.hooks.processAllTokens(tokens) : tokens).then((tokens) => opt.walkTokens ? Promise.all(this.walkTokens(tokens, opt.walkTokens)).then(() => tokens) : tokens).then((tokens) => parser3(tokens, opt)).then((html2) => opt.hooks ? opt.hooks.postprocess(html2) : html2).catch(throwError);
      }
      try {
        if (opt.hooks) {
          src = opt.hooks.preprocess(src);
        }
        let tokens = lexer2(src, opt);
        if (opt.hooks) {
          tokens = opt.hooks.processAllTokens(tokens);
        }
        if (opt.walkTokens) {
          this.walkTokens(tokens, opt.walkTokens);
        }
        let html2 = parser3(tokens, opt);
        if (opt.hooks) {
          html2 = opt.hooks.postprocess(html2);
        }
        return html2;
      } catch (e) {
        return throwError(e);
      }
    };
  }
  #onError(silent, async) {
    return (e) => {
      e.message += "\nPlease report this to https://github.com/markedjs/marked.";
      if (silent) {
        const msg = "<p>An error occurred:</p><pre>" + escape$1(e.message + "", true) + "</pre>";
        if (async) {
          return Promise.resolve(msg);
        }
        return msg;
      }
      if (async) {
        return Promise.reject(e);
      }
      throw e;
    };
  }
};
var markedInstance = new Marked();
function marked(src, opt) {
  return markedInstance.parse(src, opt);
}
marked.options = marked.setOptions = function(options2) {
  markedInstance.setOptions(options2);
  marked.defaults = markedInstance.defaults;
  changeDefaults(marked.defaults);
  return marked;
};
marked.getDefaults = _getDefaults;
marked.defaults = _defaults;
marked.use = function(...args) {
  markedInstance.use(...args);
  marked.defaults = markedInstance.defaults;
  changeDefaults(marked.defaults);
  return marked;
};
marked.walkTokens = function(tokens, callback) {
  return markedInstance.walkTokens(tokens, callback);
};
marked.parseInline = markedInstance.parseInline;
marked.Parser = _Parser;
marked.parser = _Parser.parse;
marked.Renderer = _Renderer;
marked.TextRenderer = _TextRenderer;
marked.Lexer = _Lexer;
marked.lexer = _Lexer.lex;
marked.Tokenizer = _Tokenizer;
marked.Hooks = _Hooks;
marked.parse = marked;
var options = marked.options;
var setOptions = marked.setOptions;
var use = marked.use;
var walkTokens = marked.walkTokens;
var parseInline = marked.parseInline;
var parser = _Parser.parse;
var lexer = _Lexer.lex;

// ../bin/ui/markdown.js
var esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
function allowedUrl(value) {
  if (typeof value !== "string" || !value.trim() || /[\u0000-\u001f\u007f\\]/.test(value) || value.trimStart().startsWith("//")) return false;
  try {
    const { protocol } = new URL(value, "https://dashboard.invalid/");
    return protocol === "https:" || protocol === "http:";
  } catch {
    return false;
  }
}
var titleAttr = (title) => title ? ' title="' + esc(title) + '"' : "";
var parser2 = new Marked({ renderer: {
  html: esc,
  link(href, title, label) {
    return allowedUrl(href) ? '<a href="' + esc(href) + '"' + titleAttr(title) + ">" + label + "</a>" : label;
  },
  image(href, title, alt) {
    return allowedUrl(href) ? '<img src="' + esc(href) + '" alt="' + esc(alt) + '"' + titleAttr(title) + ">" : esc(alt);
  }
} });
function renderMarkdown(text) {
  return parser2.parse(text);
}

// ../bin/ui/text.js
var SPIN = '<span class="spin" aria-hidden="true"></span>';
var DOT = '<span class="dot"></span>';
var words = (id) => String(id || "").replace(/_/g, " ").toLowerCase();
var plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;
var pill = (kind, text) => `<span class="pill ${kind}">${esc(text)}</span>`;
function link2(url, label, kind = "lnk", title = "") {
  const href = allowedUrl(url) ? esc(url) : "#";
  return `<a class="${kind}" href="${href}" target="_blank"${title && ` title="${esc(title)}"`}>${label}</a>`;
}
function ago(iso) {
  const seconds = (Date.now() - new Date(iso)) / 1e3;
  const text = seconds < 3600 ? `${Math.max(1, Math.round(seconds / 60))} min ago` : seconds < 86400 ? `${Math.round(seconds / 3600)} h ago` : `${Math.round(seconds / 86400)} d ago`;
  return `<span title="${esc(new Date(iso).toLocaleString())}">${text}</span>`;
}
var COMMIT_TYPE = /^(?:feat|fix|perf|style|test|refactor|docs|build|chore|ci|revert)(?:\([^)]*\))?!?:\s*/i;
var ISSUE_TAG = /^\[[A-Z]+-\d+\]\s*|\s*\[[A-Z]+-\d+\]$/g;
function readableTitle(text) {
  return String(text || "").replace(COMMIT_TYPE, "").replace(ISSUE_TAG, "").replace(/^./, (c) => c.toUpperCase());
}
var itemTitle = (id) => readableTitle(id.replace(/[-_]+/g, " "));

// ../bin/ui/clicks.js
function onClick(selector, handle) {
  document.addEventListener("click", (e) => {
    const target = e.target.closest(selector);
    if (target && !target.disabled) handle(target, e);
  });
}
function createClicks({ fetch, redraw }) {
  const post = (path, body) => fetch(path, {
    method: "POST",
    body: body && JSON.stringify(body),
    headers: { "Content-Type": "application/json", "X-Mission-Control": path.slice(1).split("?")[0] }
  });
  const results = /* @__PURE__ */ new Map();
  async function perform(key, pending, path, body) {
    if (results.get(key)?.busy) return;
    results.set(key, { text: pending, busy: true });
    redraw();
    let result;
    try {
      const response = await post(path, body);
      result = { text: await response.text(), ok: response.ok };
    } catch {
      result = { text: "Could not confirm the result. Check it before you try again." };
    }
    results.set(key, result);
    redraw();
    return result;
  }
  const busy = (key) => !!results.get(key)?.busy;
  const succeeded = (key) => !!results.get(key)?.ok;
  function resultState(key) {
    const result = results.get(key);
    if (!result) return "";
    const kind = result.busy ? "" : result.ok ? "ok" : "bad";
    return `<span class="rstate ${kind}" role="status">${result.busy ? SPIN : ""}${esc(result.text)}</span>`;
  }
  return { post, perform, busy, succeeded, resultState };
}

// ../bin/ui/links.js
var withoutScheme = (url) => url.replace(/^https?:\/\//, "");
var agentUrl = (terminal) => `/agent?terminal=${encodeURIComponent(terminal)}`;
var planUrl = (file) => `/plan?f=${encodeURIComponent(file)}`;
function createLinks() {
  let repos = {}, defaultRepo = null;
  function setRepos(value) {
    repos = value || {};
    defaultRepo = Object.keys(repos)[0] || null;
    for (const repo of Object.values(repos)) if (!readable(repo.tracker?.key_pattern)) repo.tracker = {};
  }
  function readable(pattern) {
    try {
      return !!new RegExp(pattern);
    } catch {
      return false;
    }
  }
  const ghBase = (repo) => `https://github.com/${repos[repo || defaultRepo]?.github || ""}`;
  const prUrl = (number, repo) => `${ghBase(repo)}/pull/${number}`;
  const prNum = (number, repo) => number ? link2(prUrl(number, repo), "#" + number) : "";
  const prPill = (number, repo) => link2(prUrl(number, repo), `PR #${number} \u2197`, "pill p-info");
  const prNumbers = (text) => [...String(text || "").matchAll(/#(\d{1,6})\b/g)].map((m) => m[1]);
  const shaLink = (sha, repo) => link2(`${ghBase(repo)}/commit/${sha}`, esc(sha.slice(0, 10)), "sha");
  function trackers() {
    return Object.values(repos).map((repo) => repo.tracker || {}).filter((t) => t.key_pattern && t.issue_url && !t.key_pattern.startsWith("#"));
  }
  function issueUrl(key, repo) {
    const own = repos[repo]?.tracker;
    const tracker = (own?.key_pattern ? [own] : trackers()).find((t) => new RegExp("^(?:" + t.key_pattern + ")$").test(key));
    return tracker?.issue_url?.replace("{key}", encodeURIComponent(key.replace(/^#/, "")));
  }
  function issueLink(key, repo, kind) {
    const url = issueUrl(key, repo);
    return allowedUrl(url) ? link2(url, esc(key), kind) : esc(key);
  }
  function boardKeys(project, item) {
    const pattern = repos[project.repo]?.tracker?.key_pattern || "[A-Z][A-Z0-9]*-\\d+";
    return [...new Set(String(item.Issues || "").match(new RegExp(pattern, "g")))];
  }
  function urlLabel(url) {
    const pr = url.match(/github\.com\/([\w.-]+\/[\w.-]+)\/pull\/(\d+)/);
    if (!pr) return withoutScheme(url).slice(0, 40) + " \u2197";
    const [, name, number] = pr;
    return `${name === repos[defaultRepo]?.github ? "" : name.split("/")[1] + " "}PR #${number} \u2197`;
  }
  function webLink(url) {
    const open = url.match(/^http:\/\/(?:127\.0\.0\.1|localhost)(?::\d+)?(\/open\?path=.+)$/);
    return open ? link2(open[1], "Open in Orca \u2197") : link2(url, esc(urlLabel(url)), "lnk", url);
  }
  function linkify(value) {
    const text = String(value ?? "");
    const keys = trackers().map((t) => t.key_pattern).join("|");
    const rule = new RegExp(`(?<url>https?://[^\\s<>"]*[^\\s<>"'.,;:)])|(?<=^|[\\s(,])#(?<pr>\\d{1,6})\\b` + (keys ? `|(?<![\\w/-])(?<key>${keys})(?![\\w-])` : ""), "g");
    let html2 = "", end = 0;
    for (const match of text.matchAll(rule)) {
      const { url, pr, key } = match.groups;
      html2 += esc(text.slice(end, match.index)) + (url ? webLink(url) : pr ? prNum(pr) : issueLink(key));
      end = match.index + match[0].length;
    }
    return html2 + esc(text.slice(end));
  }
  function needLink(url) {
    if (!allowedUrl(url)) return "";
    const file = url.match(/^(?:\.\/|\/(?!\/)(?:.*\/)?)?projects\/([^/]+)\/(board\.md|plans\/[^/]+\.md)$/);
    if (file) {
      const [, project, path] = file;
      if (path === "board.md") return `<a class="lnk" href="#${encodeURIComponent(project)}">View project</a>`;
      return link2(planUrl(project + "/" + path), "View plan \u2197");
    }
    return url.startsWith("/") ? link2(url, esc(url.split("/").pop()) + " \u2197", "lnk", url) : webLink(url);
  }
  function orcaLink(path) {
    if (!path) return "";
    return link2(
      `/open?path=${encodeURIComponent(path)}`,
      "Open in Orca \u2197",
      "pill p-accent",
      "Switch Orca to this workspace"
    );
  }
  function agentLink(worker) {
    return worker.tab ? link2(agentUrl(worker.tab), "Watch \u2197", "pill p-ok", "Switch Orca to this agent's tab") : "";
  }
  function talkLinks(snapshot, project, item) {
    const agents = (project?.workers || []).filter((w) => item && w.item === item.Item && w.tab && w.live === "live").slice(0, 3);
    if (!agents.length && snapshot.dispatcher)
      return link2(agentUrl(snapshot.dispatcher), "Talk to dispatcher \u2197", "pill talk");
    return agents.map((w) => {
      const name = String(w.title).replace(/^[\w-]+:\s*/, "");
      return link2(agentUrl(w.tab), `Talk to ${esc(name)}${w.idle ? " (idle)" : ""} \u2197`, "pill talk");
    }).join(" ");
  }
  function humanTestLinks(project, item) {
    const { url, up, file, simulators = [] } = item._human || {};
    if (!item._human) return "";
    const target = `p=${encodeURIComponent(project.id)}&item=${encodeURIComponent(item.Item)}`;
    const page = !url ? "" : up === false ? pill("p-warn", withoutScheme(url) + " is not running \u2014 the dispatcher is restarting it") : link2("/testtab?" + target, `\u25B6 Test here: ${esc(withoutScheme(url))} \u2197`, "testbtn");
    const devices = simulators.map((device) => link2(`/sim?${target}&device=${encodeURIComponent(device)}`, `\u{1F4F1} ${esc(device)} \u2197`, "pill sp")).join("");
    const steps = /^review-\d+$/.test(item.Item) ? "" : link2(planUrl(`${project.id}/plans/${file}`), "Test steps \u2197", "pill sp");
    return `<div class="testrow">${page}${devices}${steps}</div>`;
  }
  return {
    setRepos,
    ghBase,
    prUrl,
    prNum,
    prPill,
    prNumbers,
    shaLink,
    issueLink,
    boardKeys,
    linkify,
    needLink,
    orcaLink,
    agentLink,
    talkLinks,
    humanTestLinks
  };
}

// ../bin/ui/pipeline.js
var STAGES = [
  ["Design", ["DESIGN", "PLAN_REVIEW", "SIGNOFF"]],
  ["Build", ["BUILDING", "OWNER_TRY"]],
  ["Check", ["AUDIT", "REVIEW", "MANUAL_TEST"]],
  ["Ship", ["PUSHED", "SHEPHERD", "APPROVAL", "QUEUE"]],
  ["Live", ["SHIP_CHECK", "DONE"]]
];
var STEP_LABEL = {
  SIGNOFF: "your sign-off",
  BUILDING: "build",
  OWNER_TRY: "you try it",
  PUSHED: "push",
  SHEPHERD: "CI",
  SHIP_CHECK: "release"
};
var stepLabel = (id) => STEP_LABEL[id] || words(id);
var MARKS = { done: "\u2713", blocked: "!", failed: "\u2715" };
function createPipeline() {
  let order = [], drivers = {};
  function setTable(table) {
    order = table.order;
    drivers = Object.fromEntries(table.steps.map((step) => [step.name, step.driver]));
  }
  function stageIndex(id) {
    const at = order.indexOf(id);
    for (let i = at; i >= 0; i--) {
      const stage = STAGES.findIndex(([, ids]) => ids.includes(order[i]));
      if (stage >= 0) return stage;
    }
    return at >= 0 ? 0 : -1;
  }
  const isEarly = (id) => [0, 1].includes(stageIndex(id));
  const isLive = (id) => stageIndex(id) === STAGES.length - 1;
  function stagesOf(gates) {
    const extras = Object.entries(gates).filter(([id, gate]) => !order.includes(id) && gate.after).map(([id, gate]) => ({ id, label: gate.label || stepLabel(id), after: gate.after }));
    return STAGES.map(([label], stage) => ({
      label,
      steps: order.filter((id) => stageIndex(id) === stage).flatMap((id) => [{ id, label: stepLabel(id) }, ...extras.filter((extra) => extra.after === id)])
    })).filter(({ steps }) => steps.length);
  }
  function currentStep(phase) {
    if (phase.side === "SIGNOFF_OWNER" && order.includes("SIGNOFF")) return "SIGNOFF";
    if (phase.side === "BLOCKED_APPROVAL") return "APPROVAL";
    return phase.phase;
  }
  function stepState(id, gate, offset, blocked) {
    if (offset === 0) return blocked ? "blocked" : "now";
    if (gate?.last === "FAIL") return "failed";
    if (gate?.last === "SKIP") return "skipped";
    if (!(offset < 0)) return "todo";
    return drivers[id] === "OWNER" && gate?.last !== "PASS" ? "missed" : "done";
  }
  function stepTitle(label, gate, state) {
    if (state === "missed") return `${label}: never happened (no gate line)`;
    if (!gate) return "";
    if (gate.last === "SKIP") return `${label}: skipped${gate.reason ? " \u2014 " + gate.reason : ""}`;
    return `${label}: ${plural(gate.fails, "failed round")}; last ${gate.last}` + (gate.round ? ` (r${gate.round})` : "") + (gate.time ? ` at ${gate.time}` : "");
  }
  function stepNode({ id, label }, gate, offset, blocked) {
    const state = stepState(id, gate, offset, blocked), title = stepTitle(label, gate, state);
    return `<div class="dn ${state}"${title && ` title="${esc(title)}"`}><div class="node">${MARKS[state] || ""}</div><div class="lab">${esc(label)}</div></div>`;
  }
  function pipeline(phase, item) {
    const gates = item._gates || {}, stages = stagesOf(gates);
    const ids = stages.flatMap(({ steps }) => steps.map((step) => step.id));
    const current = ids.indexOf(ids.includes(phase.unknown) ? phase.unknown : currentStep(phase));
    const offset = (id) => current < 0 ? Infinity : ids.indexOf(id) - current;
    const blocked = !!phase.side && !["QUEUED", "PAUSED"].includes(phase.side);
    const groups = stages.map(({ label, steps }) => {
      const state = offset(steps.at(-1).id) < 0 ? "done" : offset(steps[0].id) <= 0 ? "now" : "todo";
      const nodes = steps.map((step) => stepNode(step, gates[step.id], offset(step.id), blocked)).join("");
      return `<div class="dg ${state}"><div class="gh">${label}</div><div class="gn">${nodes}</div></div>`;
    }).join("");
    const detail = words(item.Phase);
    const caption = phase.side === "QUEUED" || detail === words(phase.phase) ? "" : detail;
    return `<div class="dstep">${groups}</div>` + (caption && `<div class="now-cap">${esc(caption.slice(0, 90))}</div>`);
  }
  function phasePill(text, phase) {
    if (["QUEUED", "PAUSED"].includes(phase.side)) return pill("p-mute", words(phase.side));
    if (phase.side) return pill("p-warn", words(phase.side));
    if (phase.phase) return pill("sp", words(phase.phase));
    return pill("p-mute", String(text).slice(0, 30) || "\u2014");
  }
  return { setTable, isEarly, isLive, pipeline, phasePill };
}

// ../bin/ui/projects.js
var section = (title, body) => `<div class="sub"><h4>${title}</h4>${body}</div>`;
var emptyNote = (text) => `<div class="empty">${text}</div>`;
function prPills(pr) {
  const { state, isInMergeQueue, queue, reviewDecision: review, checks } = pr;
  const stateKind = { MERGED: "p-ok", CLOSED: "p-bad" }[state] || "p-info";
  const reviewKind = { APPROVED: "p-ok", CHANGES_REQUESTED: "p-warn" }[review] || "p-mute";
  const checksKind = { SUCCESS: "p-ok", FAILURE: "p-bad", ERROR: "p-bad" }[checks] || "p-info";
  return pill(stateKind, words(state)) + (isInMergeQueue ? pill("p-accent", "merge queue \xB7 " + words(queue)) : "") + (review ? pill(reviewKind, "review: " + words(review)) : "") + (checks ? pill(checksKind, "checks: " + words(checks)) : "");
}
function releaseLink({ state, url }) {
  const label = {
    failed: "Release failed \u2014 open the deploy run",
    approval: "Prod deploy waits for your approval \u2014 approve it"
  }[state] || "Releasing \u2014 watch the deploy";
  return link2(url, `${state === "releasing" ? SPIN : DOT}${label} \u2197`, state === "failed" ? "relbtn bad" : "relbtn");
}
function issuePill(state) {
  return pill({ IN_REVIEW: "p-info", IN_PROGRESS: "p-accent", DONE: "p-ok" }[state] || "p-mute", words(state));
}
function costPill({ tokens, minutes, over }) {
  const amount = tokens >= 1e6 ? (tokens / 1e6).toFixed(1) + "M" : Math.round(tokens / 1e3) + "k";
  const title = "tokens and agent minutes used by this item so far" + (over ? " \u2014 over the step budget" : "");
  return `<span class="pill p-mute" title="${title}">${over ? "\u26A0 " : ""}${amount} tokens \xB7 ${Math.round(minutes)} min</span>`;
}
function sessionActivity({ at, state, newer }) {
  const time = new Date(at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  const label = state === "running" ? "Agent working" : "Last agent activity";
  return `<div class="latest">${label} \xB7 ${esc(time)}${newer ? " \xB7 Newer than board update" : ""}</div>`;
}
function shortTime(at) {
  const [day, time] = [at.slice(0, 10), at.slice(11)];
  return day === (/* @__PURE__ */ new Date()).toLocaleDateString("sv") ? time : day.slice(5).replace("-", ".") + " " + time;
}
function shipBlockers(item) {
  const labels = item.label_blockers || [];
  const title = labels.length ? "Not labelled: " + labels.join("; ") : "";
  return `<div class="blockers" title="${esc(title)}"><b>Not queued yet:</b> ${item.ship_blockers.map(esc).join(" \xB7 ")}</div>`;
}
function planLinks(project, item) {
  const links = item._plans.map((file) => {
    const name = file.replace(item.Item + "-", "").replace(/\.md$/, "");
    return link2(planUrl(`${project.id}/plans/${file}`), esc(name) + " \u2197", "pill sp");
  });
  return `<div class="plans">${links.join("")}</div>`;
}
function createProjects({ links, steps, shots }) {
  const { prUrl, prPill, prNumbers, issueLink, linkify, orcaLink, agentLink, boardKeys, humanTestLinks } = links;
  function taskTitle(project, item) {
    const keys = boardKeys(project, item), [number] = prNumbers(item.PR);
    const issue = project.issues?.find((i) => keys.includes(i.key));
    const pr = project.prs.find((p) => String(p.number) === number);
    const title = issue?.title || item._review?.title || pr?.title;
    return title ? readableTitle(title) : itemTitle(item.Item);
  }
  function prRow(project, number) {
    const pr = project.prs.find((p) => String(p.number) === number);
    return `<div class="pr">${prPill(number, project.repo)}${pr ? prPills(pr) : ""}</div>` + (pr?.title ? link2(prUrl(number, project.repo), esc(pr.title), "prtitle") : "") + (pr?.release ? releaseLink(pr.release) : "");
  }
  function agentRow(worker, title, detail) {
    return `<div class="agent"><span class="ad ${worker.live === "live" ? "live" : "other"}"></span>
      <div style="flex:1"><div class="t">${esc(title)}</div><div class="w">${esc(detail)}</div></div>
      ${agentLink(worker)}</div>`;
  }
  function itemAgent(worker) {
    const title = worker.title.split(":").slice(1).join(":").trim() || worker.title;
    return agentRow(worker, title, worker.idle ? "idle (kept)" : worker.live);
  }
  function progress(item) {
    const { _latest: latest, _session: session } = item;
    return `<div class="wait">${linkify(item["Waiting for"])}</div>` + (latest ? `<div class="latest"><time>${esc(shortTime(latest.at))}</time> ${linkify(latest.text.slice(0, 280))}</div>` : "") + (session ? sessionActivity(session) : "");
  }
  function issueRow(project, item) {
    return `<div>${boardKeys(project, item).map((key) => issueLink(key, project.repo)).join(" ")}</div>`;
  }
  function itemCard(project, item) {
    const phase = item._phase, id = esc(item.Item), early = steps.isEarly(phase.phase);
    const open = !steps.isLive(phase.phase);
    const agents = project.workers.filter((w) => w.item === item.Item);
    const numbers = prNumbers(item.PR);
    const prs = numbers.map((number) => prRow(project, number)).join("") || emptyNote("No PR yet.");
    const workspace = (item._path || "").split("/").pop();
    const showIssues = open && (early || phase.side) && boardKeys(project, item).length;
    return `<div class="box">
      <div class="top">
        <span class="name" data-item="${id}" title="${id}">${esc(taskTitle(project, item))}</span>
        ${steps.phasePill(item.Phase, phase)}${item._cost ? costPill(item._cost) : ""}
        <span style="margin-left:auto">${orcaLink(item._path)}</span></div>
      ${steps.pipeline(phase, item)}
      ${phase.phase === "OWNER_TRY" ? humanTestLinks(project, item) : ""}
      ${open ? progress(item) : ""}
      ${item.ship_blockers?.length ? shipBlockers(item) : ""}
      ${numbers.length || !early ? section("Pull request", prs) : ""}
      ${open && agents.length ? section("Agents", agents.map(itemAgent).join("")) : ""}
      ${item._shots?.length ? shots.shotBox(project, item) : ""}
      ${item._plans?.length ? section("Plans and reviews", planLinks(project, item)) : ""}
      ${showIssues ? section("Issues", issueRow(project, item)) : ""}
      ${open && workspace ? `<div class="ws">workspace \xB7 ${esc(workspace.slice(0, 60))}</div>` : ""}
    </div>`;
  }
  function activityLog(lines) {
    return [...lines].reverse().map((line) => {
      const [, time, text] = line.match(/^\d{4}-\d{2}-\d{2}\s+(\d{1,2}:\d{2})?\s*(.*)$/) || [];
      return `<li>${time ? `<time>${time}</time>` : ""}${linkify(text ?? line)}</li>`;
    }).join("");
  }
  function boardIssues(project) {
    const titles = /* @__PURE__ */ new Map();
    for (const item of project.items)
      for (const key of boardKeys(project, item))
        if (!titles.has(key)) titles.set(key, taskTitle(project, item));
    return [...titles].map(([key, title]) => `<div class="issue">${issueLink(key, project.repo, "k")}<span class="ti">${esc(title)}</span></div>`).join("") || emptyNote("No issues linked on this board.");
  }
  function trackerIssues({ issues }) {
    if (issues === null) return emptyNote("The tracker cannot be read now.");
    return (issues || []).map(({ state, url, key, title }) => `<div class="issue ${["DONE", "CANCELED"].includes(state) ? "done" : ""}">${link2(url, esc(key), "k")}
        <span class="ti">${esc(title)}</span>${issuePill(state)}</div>`).join("") || emptyNote("No issues in the tracker project.");
  }
  function projectHtml(project) {
    const items = project.items.filter((item) => !item._in_history && item._phase.phase !== "DONE");
    const names = new Set(items.map((item) => item.Item));
    const others = project.workers.filter((w) => !names.has(w.item));
    const noTracker = project.issues === null && !project.tracker_project && !project.tracker_url;
    return `<div class="project">
      <div class="boxes">${items.map((item) => itemCard(project, item)).join("") || emptyNote("No items.")}</div>
      ${others.length ? `<h2 style="margin-top:16px">Other agents</h2><div class="card">
        ${others.map((w) => agentRow(w, w.title, `${w.workspace} \xB7 ${w.live}`)).join("")}</div>` : ""}
      <div class="grid" style="margin-top:16px">
        <div><h2>Recent activity</h2><ul class="log">${activityLog(project.log)}</ul></div>
        <div><h2>${noTracker ? "Issues on this board" : "All tracker issues"}</h2>
          <div class="card issues">${noTracker ? boardIssues(project) : trackerIssues(project)}</div></div>
      </div></div>`;
  }
  return { projectHtml, taskTitle };
}

// ../bin/ui/releases.js
var appId = (app) => `${app.repo}/${app.key}`;
var releaseKey = (app) => "release:" + appId(app);
var rollbackKey = (app) => "rollback:" + appId(app);
var shortSha = (sha) => sha.slice(0, 10);
var runLink = (url, label = "run \u2197") => link2(url, label, "pill p-mute");
var warningRows = (warnings) => warnings.length ? `<div>${warnings.map((text) => `<div class="warn">\u26A0 ${esc(text)}</div>`).join("")}</div>` : "";
var warningText = (warnings) => warnings.length ? "\n\nWarnings:\n" + warnings.map((text) => "  \u26A0 " + text).join("\n") : "";
var prText = (prs) => prs.map((pr) => `  #${pr.number || shortSha(pr.sha)} ${pr.title} (${pr.author})`).join("\n") || "  (no PR under the app paths; the run ships other changes)";
function createReleases({ confirm, snapshot, links, clicks }) {
  const { prNum, shaLink } = links, { perform, busy, resultState } = clicks;
  const releases = () => snapshot().releases || [];
  function shipWarnings(app, prs) {
    const warnings = [];
    const migrations = prs.flatMap((pr) => pr.migrations || []).map((file) => file.split("/").slice(-3).join("/"));
    if (migrations.length) warnings.push(`DB migration added: ${migrations.join(", ")}`);
    const schema = prs.filter((pr) => pr.schema).map((pr) => "#" + (pr.number || shortSha(pr.sha)));
    if (schema.length)
      warnings.push(`API schema changes in ${schema.join(", ")}: release the other apps after this`);
    const needed = [...new Set(prs.flatMap((pr) => pr.deploy_first || []))].map((number) => "#" + number);
    if (needed.length) {
      const first = releases().find((other) => other.repo === app.repo && other.deploy_first);
      warnings.push(`Release ${first ? first.name : "the deploy-first app"} first: this build needs the API schema change of ${needed.join(", ")}, which is not live yet`);
    }
    return warnings;
  }
  const latestButton = (app) => `<button class="go" data-latest="1" ${busy(releaseKey(app)) ? "disabled" : ""}>Release latest</button>`;
  function releaseControl(app, index) {
    const { run, no_run: reason } = app.prs[index], id = run?.run_id;
    const isNewest = id && app.prs.findIndex((pr) => pr.run?.run_id === id) === index;
    if (!isNewest) return `<span class="why">${esc(reason)}</span>`;
    if (id === app.latest?.run_id) return latestButton(app);
    return `<button class="go small" data-upto="${index}" ${busy(releaseKey(app)) ? "disabled" : ""}>Release up to here</button>`;
  }
  function prRow(app, pr, index) {
    return `<div class="relpr" data-i="${index}">
      <div><div class="t">${esc(readableTitle(pr.title))} ${prNum(pr.number, app.repo)}</div>
        <div class="m">${esc(pr.author)} \xB7 merged ${ago(pr.merged)} \xB7 ${shaLink(pr.sha, app.repo)}</div>
        ${warningRows(shipWarnings(app, [pr]))}</div>
      <div class="acts">${releaseControl(app, index)}</div></div>`;
  }
  function latestRun(app) {
    const { latest, prs, repo } = app;
    if (!latest)
      return `<span class="m">${prs.length ? "No deploy run waits for approval yet." : "Nothing to release."}</span>`;
    const inList = prs.some((pr) => pr.run?.run_id === latest.run_id);
    const ships = prs.filter((pr) => app.latest_ships.includes(pr.sha)).length;
    return `${inList ? "" : latestButton(app)}
      <span class="m">ships ${plural(ships, "PR")} \xB7 ${shaLink(latest.sha, repo)}</span>
      ${runLink(latest.url, "waiting run \u2197")}`;
  }
  function appCard(app) {
    const { name, environment, error, live, prs, repo } = app;
    const title = `<h3>${esc(name)}</h3><span class="pid">${esc(environment)}</span>`;
    if (error)
      return `<div class="card rel"><div class="relhead">${title}</div>
        <div class="warn">Cannot read: ${esc(error)}</div></div>`;
    const deploying = (app.deploying || []).map((run) => `<div class="live">${pill("p-info", "deploying now")} ${shaLink(run.sha, repo)} ${runLink(run.url)}</div>`);
    return `<div class="card rel" data-app="${esc(appId(app))}">
      <div class="relhead">${title}
        ${prs.length ? pill("p-warn", plural(prs.length, "unreleased PR")) : pill("p-ok", "up to date")}</div>
      <div class="live"><b>Live now</b> ${shaLink(live.sha, repo)} \xB7 ${ago(live.at)} \xB7 ${prNum(live.number, repo)}
        ${esc(readableTitle(live.title))} ${live.url ? runLink(live.url) : ""}</div>
      ${deploying.join("")}
      <div class="latest">${latestRun(app)}${resultState(releaseKey(app))}</div>
      ${prs.map((pr, index) => prRow(app, pr, index)).join("")}</div>`;
  }
  function deployRow(app, deploy) {
    const removed = deploy.removes.map((pr) => `${prNum(pr.number, app.repo)} ${esc(pr.title)}`);
    const button = `<button class="go small back" data-rollback="${esc(deploy.run_id)}" ${busy(rollbackKey(app)) ? "disabled" : ""}>Rollback</button>`;
    return `<div class="relpr">
      <div><div class="t">${shaLink(deploy.sha, app.repo)} ${prNum(deploy.number, app.repo)} ${esc(deploy.title)}</div>
        <div class="m">went live ${ago(deploy.at)}${deploy.url ? " \xB7 " + link2(deploy.url, "run \u2197", "") : ""}</div>
        ${removed.length ? `<div class="m">removes ${plural(removed.length, "PR")}:<br>${removed.join("<br>")}</div>` : ""}
        ${warningRows(deploy.warnings)}</div>
      <div class="acts">${deploy.can_rerun ? button : '<span class="why">older than 30 days: GitHub cannot re-run it</span>'}</div></div>`;
  }
  function rollbackCard(app) {
    const rows = (app.history || []).map((deploy) => deployRow(app, deploy)).join("");
    return `<div class="card rel" data-app="${esc(appId(app))}">
      <div class="relhead"><h3>${esc(app.name)}</h3><span class="m">"Rollback" removes that deploy and every newer one:
        it re-runs the production deploy just before it, which then waits for your approval like any production deploy.
        Other environments are not touched.</span></div>
      ${rows || '<div class="m">No earlier successful production deploy found.</div>'}
      <div class="latest">${resultState(rollbackKey(app))}</div></div>`;
  }
  function renderReleases() {
    document.getElementById("rellist").innerHTML = releases().map(appCard).join("") || `<div class="card muted">${SPIN}Loading the deploys from GitHub\u2026</div>`;
    document.getElementById("rollback").innerHTML = releases().filter((app) => !app.error).map(rollbackCard).join("");
  }
  const appOf = (el) => releases().find((app) => appId(app) === el.closest(".rel").dataset.app);
  function shippedBy(button, app) {
    return button.dataset.latest ? app.prs.filter((pr) => app.latest_ships.includes(pr.sha)) : app.prs.slice(Number(button.dataset.upto));
  }
  async function startRun(action, key, app, runId, question, label, pending) {
    const { repo, revision } = app;
    if (await confirm(question, label))
      await perform(key, pending, "/" + action, { app: app.key, repo, run_id: runId, revision });
  }
  onClick("#rellist button", (button) => {
    const app = appOf(button), prs = shippedBy(button, app);
    const run = button.dataset.latest ? app.latest : prs[0].run;
    const question = `Release ${app.name} to production (${app.environment})?

These PRs ship:
${prText(prs)}` + warningText(shipWarnings(app, prs));
    startRun("release", releaseKey(app), app, run.run_id, question, "Release to production", "approving\u2026");
  });
  onClick("[data-rollback]", (button) => {
    const app = appOf(button), runId = Number(button.dataset.rollback);
    const deploy = app.history.find((entry) => entry.run_id === runId);
    const removed = deploy.removes.map((pr) => `  #${pr.number} ${pr.title}`).join("\n");
    const question = `Roll back ${deploy.title} on ${app.name}?

This removes:
${removed || "  (no PR under the app paths)"}

It re-runs the production deploy of ${shortSha(deploy.target_sha)}, which then waits for your approval in GitHub like any production deploy.` + warningText(deploy.warnings);
    startRun("rollback", rollbackKey(app), app, runId, question, "Start rollback", "starting the re-run\u2026");
  });
  onClick(".relhead .jump", () => document.getElementById("rollback-title").scrollIntoView());
  function markShips(button, on) {
    const app = appOf(button), ships = shippedBy(button, app);
    button.closest(".rel").querySelectorAll(".relpr").forEach((row) => row.classList.toggle("ships", on && ships.includes(app.prs[row.dataset.i])));
  }
  for (const [event, on] of [["mouseover", true], ["mouseout", false]])
    document.addEventListener(event, (e) => {
      const button = e.target.closest("#rellist button");
      if (button) markShips(button, on);
    });
  return { renderReleases };
}

// ../bin/ui/replies.js
function createReplies({ post, redraw, snapshot }) {
  const needKey = (need) => JSON.stringify([need.project || "", need.ids]);
  const answered = /* @__PURE__ */ new Set();
  const sending = /* @__PURE__ */ new Set(), errors = /* @__PURE__ */ new Map(), drafts = /* @__PURE__ */ new Map();
  const isOpen = (need) => !answered.has(needKey(need));
  function forgetAnswered(needs) {
    const listed = new Set(needs.map(needKey));
    for (const key of answered) if (!listed.has(key)) answered.delete(key);
  }
  function resolveBox(need) {
    const key = needKey(need), tip = "reply-tip-" + encodeURIComponent(key);
    const requests = need.ids.length > 1 ? `all ${need.ids.length} requests` : "this request";
    const reader = need.agent ? "agent and dispatcher" : "dispatcher";
    return `<div class="resolve" data-need="${esc(key)}" data-revision="${esc(need.revision)}">
      <input type="text" maxlength="1500" aria-label="Reply" aria-describedby="${tip}" enterkeyhint="send"
        placeholder="Reply to ${reader}">
      <span class="reply-action">
        <button class="respond" aria-describedby="${tip}" disabled>Respond</button>
        <span class="reply-tip" id="${tip}" role="tooltip">
          Respond or press Enter to send your reply and clear ${requests}. The agent will ask again if needed.</span>
      </span>
      <button class="close">Mark resolved</button>
      <span class="rstate" role="status"></span></div>`;
  }
  function updateBox(box) {
    const field = box.querySelector("input"), status = box.querySelector(".rstate");
    const respond = box.querySelector(".respond"), close = box.querySelector(".close");
    const { need: key, changed } = box.dataset, busy = sending.has(key), error = errors.get(key);
    field.disabled = busy || !!(snapshot().dry || snapshot().syncing);
    close.disabled = field.disabled || !!changed;
    respond.disabled = close.disabled || !field.value.trim();
    close.textContent = field.value.trim() ? "Send & resolve" : "Mark resolved";
    status.classList.toggle("bad", !!error);
    if (busy) status.innerHTML = SPIN + "Sending\u2026";
    else status.textContent = changed ? "Request or recipient changed. Check and edit your reply before sending." : error || "";
  }
  async function answer(box, action) {
    const { need: key, revision, changed } = box.dataset, field = box.querySelector("input"), note = field.value;
    if (changed || field.disabled || sending.has(key) || action === "respond" && !note.trim()) return;
    const [project, ids] = JSON.parse(key);
    const currentBox = () => [...document.querySelectorAll(".resolve")].find((el) => el.dataset.need === key);
    sending.add(key);
    errors.delete(key);
    updateBox(box);
    try {
      const response = await post("/" + action, { ids, project, note, revision });
      if (!response.ok) {
        errors.set(key, response.status < 500 ? await response.text() : "Could not confirm delivery. Check before retrying.");
        return;
      }
      drafts.delete(draftKey(field));
      const current = currentBox();
      if (current) current.querySelector("input").value = "";
      answered.add(key);
      redraw();
    } catch {
      errors.set(key, "Delivery unconfirmed. Check before retrying.");
    } finally {
      sending.delete(key);
      const current = currentBox();
      if (current) updateBox(current);
    }
  }
  onClick(".resolve .respond", (button) => answer(button.closest(".resolve"), "respond"));
  onClick(".resolve .close", (button) => answer(button.closest(".resolve"), "resolve"));
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.isComposing || e.keyCode === 229 || !e.target.matches?.(".resolve input")) return;
    e.preventDefault();
    e.stopPropagation();
    if (!e.repeat) answer(e.target.closest(".resolve"), "respond");
  }, true);
  document.addEventListener("input", (e) => {
    const box = e.target.closest(".resolve");
    if (!box) return;
    delete box.dataset.changed;
    errors.delete(box.dataset.need);
    updateBox(box);
  });
  function draftKey(field) {
    const { need } = field.closest("[data-need]")?.dataset || {};
    return need ? "resolve:" + need : field.dataset.n ? "note:" + field.dataset.n : null;
  }
  const textFields = () => [...document.querySelectorAll("input[type=text], textarea")].filter(draftKey);
  function keepTyping(render) {
    let focus = null;
    for (const field of textFields()) {
      const key = draftKey(field);
      if (!field.value) drafts.delete(key);
      else if (!field.closest("[data-changed]"))
        drafts.set(key, { value: field.value, revision: field.closest(".resolve")?.dataset.revision });
      if (field === document.activeElement) focus = { key, start: field.selectionStart, end: field.selectionEnd };
    }
    render();
    for (const field of textFields()) {
      const key = draftKey(field), draft = drafts.get(key), box = field.closest(".resolve");
      if (draft && !field.value) field.value = draft.value;
      if (box && draft && draft.revision !== box.dataset.revision) box.dataset.changed = "true";
      if (box) updateBox(box);
      if (focus?.key === key) {
        field.focus();
        field.setSelectionRange(focus.start, focus.end);
      }
    }
  }
  return { isOpen, forgetAnswered, resolveBox, keepTyping };
}

// ../bin/ui/review-check.js
function reviewCheck(fetch) {
  const button = document.getElementById("check-reviews");
  const status = document.getElementById("check-status");
  let sending = false;
  let snapshot = {};
  let error = "";
  function render(data) {
    const { state, at, empty } = data.review_check || {};
    if (state !== snapshot.review_check?.state || at !== snapshot.review_check?.at) error = "";
    snapshot = data;
    const blocked = data.syncing ? "Waiting for the board to refresh." : data.dry ? "Checks are disabled in preview." : state === "unavailable" ? "Cannot read the reviews board." : "";
    const pending = state === "pending";
    button.disabled = sending || pending || !!blocked;
    button.textContent = sending ? "Requesting\u2026" : pending ? "Checking\u2026" : "Check for updates";
    const messages = {
      pending: "Waiting for the dispatcher to report back.",
      partial: "Some sources could not be checked. Try again.",
      complete: empty ? "No new requests." : "Check complete. The board refreshes automatically.",
      unconfirmed: "No result confirmed after 5 minutes. You can retry."
    };
    const last = at ? "Last scan \xB7 " + at : "";
    const details = [messages[state], last].filter(Boolean).join(" ");
    status.textContent = blocked || (sending ? "" : error || details);
  }
  button.addEventListener("click", async () => {
    if (button.disabled || sending) return;
    sending = true;
    error = "";
    render(snapshot);
    try {
      const response = await fetch("/check-reviews", { method: "POST", headers: { "X-Mission-Control": "check-reviews" } });
      if (response.ok) snapshot = { ...snapshot, review_check: { state: "pending" } };
      else error = await response.text();
    } catch {
      error = "Could not confirm the request. Check the connection.";
    } finally {
      sending = false;
      render(snapshot);
    }
  });
  return render;
}

// ../bin/ui/reviews.js
var approveKey = (number, head) => `approve:${number}:${head ?? ""}`;
var isDone = (phase) => /DONE/.test(phase || "");
var isReady = (phase) => /READY/.test(phase || "");
function reviewStatus(phase) {
  const text = String(phase || "").toUpperCase();
  if (isReady(text)) return "ready for you";
  if (/QA|TEST|REDO/.test(text)) return "agent is testing";
  if (/PREPAR|QUEUED|SETUP|START/.test(text)) return "preparing";
  if (/APPROVED/.test(text)) return "";
  return words(text);
}
var lineCount = (file) => `<span class="add">+${file.add}</span> <span class="del">-${file.del}</span>`;
function orderedGuide(guide) {
  const rank = (part) => /^## What (the PR )?change/i.test(part) ? 0 : /^## (My take|First look)/i.test(part) ? 1 : 2;
  const parts = guide.replace(/^(Test here|Simulator):.*\n+/gm, "").split(/^(?=## )/m);
  return parts.filter((part) => part.startsWith("## ")).sort((a, b) => rank(a) - rank(b)).join("").replace(/^## My take \(for [^)]*\)/m, "## My take");
}
function recheckVerdict(guide) {
  const verdict = String(guide || "").match(/^Recheck:\s*(.+)$/m)?.[1];
  if (!verdict) return '<div class="m">The agent is judging whether a re-check is worth it\u2026</div>';
  const worth = /worth/i.test(verdict) && !/not needed/i.test(verdict);
  const reason = verdict.replace(/^(worth it|not needed)\s*[—-]\s*/i, "");
  return `<div class="verdict ${worth ? "bad" : "ok"}">${worth ? "\u27F3 Re-check: " : "\u2713 No re-check needed: "}${esc(reason)}</div>`;
}
function changedSinceApproval({ since, guide }) {
  const commits = since.commits.map(({ sha, merge, title, author }) => `<div>${esc(sha)}
    ${merge ? '<span class="m">merged the base branch into the branch (no own change)</span>' : esc(title)}
    <span class="m">${esc(author)}</span></div>`);
  const files = since.files.map((file) => `${esc(file.path)} ${lineCount(file)}`);
  return `<div class="since"><b>Changed since your approval</b> \xB7 ${link2(since.url, "diff since approval \u2197", "")}
    ${recheckVerdict(guide)}
    <div class="files">${commits.join("")}</div>
    <div class="files m">${files.join("<br>")}</div></div>`;
}
function createReviews({ confirm, snapshot, links, clicks, shots }) {
  const { ghBase, prUrl, prPill, orcaLink, humanTestLinks, talkLinks } = links;
  const { perform, busy, succeeded, resultState } = clicks;
  const list2 = document.getElementById("revlist");
  function reviewGuide({ guide, repo, head }) {
    if (!guide) return '<p class="muted">The short summary of the PR comes in a minute.</p>';
    const box = document.createElement("div");
    box.innerHTML = renderMarkdown(orderedGuide(guide));
    if (head) for (const code of box.querySelectorAll("code")) {
      const place = code.textContent.match(/^([\w./@()\[\]-]+\.[a-z]{1,5}):(\d+)(?:-(\d+))?$/);
      if (!place) continue;
      const [, file, first, last] = place, a = document.createElement("a");
      a.href = `${ghBase(repo)}/blob/${head}/${file}#L${first}${last ? "-L" + last : ""}`;
      a.target = "_blank";
      code.replaceWith(a);
      a.appendChild(code);
    }
    return box.innerHTML;
  }
  function cardState() {
    const keys = (selector) => new Set([...list2.querySelectorAll(selector)].map((el) => el.closest("details").dataset.k));
    const open = keys("details[open]"), closed = keys("details:not([open])");
    const notes = new Map([...list2.querySelectorAll("textarea[data-n]")].map((field) => [field.dataset.n, field.value]));
    return {
      isOpen: (key, byDefault = false) => open.has(key) || byDefault && !closed.has(key),
      allShots: keys('.review-more[aria-expanded="true"]'),
      note: (number) => notes.get(String(number)) || ""
    };
  }
  function approveBox(number, head, state) {
    const key = approveKey(number, head);
    return `<textarea data-n="${number}" data-head="${esc(head)}"
        placeholder="Optional comment with the approval">${esc(state.note(number))}</textarea>
      <button ${busy(key) ? "disabled" : ""}>\u2713 Approve on GitHub</button>${resultState(key)}`;
  }
  function reviewCard(project, item, state) {
    const review = item._review || {}, { since, files = [] } = review;
    const number = review.number || String(item.PR || "").match(/\d+/)?.[0] || "";
    const url = prUrl(number, project.repo), status = reviewStatus(item.Phase);
    const approved = review.approved || succeeded(approveKey(number, review.head));
    const cardKey = number + "-all", shotsKey = number + "-shots";
    const part = (name, title, body, byDefault) => {
      const key = `${number}-${name}`;
      return `<details data-k="${key}" ${state.isOpen(key, byDefault) ? "open" : ""}>
        <summary>${title}</summary>${body}</details>`;
    };
    const facts = [
      review.author,
      item.Issues,
      review.branch,
      `+${review.additions ?? "?"} \u2212${review.deletions ?? "?"} in ${files.length} files`,
      item.Ports
    ];
    const canTest = item._human?.url || item._human?.simulators?.length;
    const gallery = !item._shots?.length ? item._shot_pending ? '<p class="muted">Screenshots are being taken\u2026</p>' : "" : part("shots", shots.shotHeading(item), `<div class="shots">${shots.shotTiles(project, item)}</div>
        <button type="button" class="review-more" hidden aria-expanded="${state.allShots.has(shotsKey)}">
        </button>`, true);
    const fileRows = files.map((file) => `<div>${link2(url + "/files", esc(file.path), "")} ${lineCount(file)}</div>`);
    return `<details class="card rev ${approved ? "done" : ""}" data-k="${cardKey}"
        ${state.isOpen(cardKey, !review.approved || !!since) ? "open" : ""}>
      <summary class="revsum"><div class="revhead">
        <div><div class="t">${approved ? pill("p-ok appr", "\u2713 Approved") : ""}
            ${since ? pill("p-warn appr", "changed since your approval") : ""}
            ${esc(review.title || item["Last event"] || item.Item)}</div>
          <div class="m">${facts.map(esc).join(" \xB7 ")}</div></div>
        ${status ? pill(isReady(item.Phase) ? "p-ok" : "p-warn", status) : ""}</div></summary>
      <div class="acts">${canTest ? humanTestLinks(project, item) : ""}
        ${prPill(number, project.repo)}${link2(url + "/files", "Files changed \u2197", "pill p-info")}
        ${orcaLink(item._path)}${talkLinks(snapshot(), project, item)}</div>
      ${gallery}
      ${since ? changedSinceApproval(review) : ""}
      ${part("guide", "Review guide", `<div class="guide">${reviewGuide(review)}</div>`)}
      ${files.length ? part("files", `Changed files \xB7 ${files.length}`, `<div class="files">${fileRows.join("")}</div>`) : ""}
      <div class="approve">${approved ? pill("p-ok", "\u2713 You approved this PR") : approveBox(number, review.head, state)}</div>
    </details>`;
  }
  function renderReviews(project) {
    const items = (project?.items || []).filter((item) => !isDone(item.Phase)), state = cardState();
    gridObserver.disconnect();
    list2.innerHTML = items.map((item) => reviewCard(project, item, state)).join("") || '<div class="card muted">No review requests right now. When a teammate asks you to review a PR, it shows here.</div>';
    for (const button of list2.querySelectorAll(".review-more")) gridObserver.observe(button.previousElementSibling);
  }
  function fitGallery(button) {
    const grid = button.previousElementSibling, tracks = getComputedStyle(grid).gridTemplateColumns;
    if (!tracks || tracks === "none") return;
    const columns = tracks.split(" ").length, extra = grid.children.length - columns;
    const expanded = button.getAttribute("aria-expanded") === "true";
    [...grid.children].forEach((shot, index) => {
      shot.hidden = !expanded && index >= columns;
    });
    button.hidden = extra <= 0;
    if (extra > 0) button.textContent = expanded ? "Show first row" : `Show ${extra} more`;
  }
  const gridObserver = new ResizeObserver((entries) => {
    for (const { target, contentRect } of entries)
      if (contentRect.width && target.isConnected) fitGallery(target.nextElementSibling);
  });
  onClick(".review-more", (button) => {
    button.setAttribute("aria-expanded", String(button.getAttribute("aria-expanded") !== "true"));
    fitGallery(button);
  });
  onClick(".approve button", async (button) => {
    const field = button.closest(".approve").querySelector("textarea");
    const { n: number, head } = field.dataset, note = field.value;
    if (!await confirm(`Approve PR #${number} on GitHub as you?`, "Approve on GitHub")) return;
    const result = await perform(
      approveKey(number, head),
      "approving\u2026",
      `/approve?item=review-${number}`,
      { note, head }
    );
    if (result?.ok) list2.querySelector(`.rev[data-k="${number}-all"]`)?.removeAttribute("open");
  });
  return { renderReviews };
}

// ../bin/ui/services.js
var portLinks = (ports) => ports.map((port) => link2(`http://localhost:${port}`, ":" + port, "port")).join(" ");
var folderEnd = (folder) => esc((folder || "").slice(-60));
var isStale = (server) => server.state === "STALE";
function serverRow(server) {
  const { ports, kind, item, project, folder, why, age_h: hours, pid } = server;
  const [color, label] = isStale(server) ? ["p-warn", "stale"] : ["p-ok", "in use"];
  const owner = item ? `<b>${esc(item)}</b> <span class="muted">${esc(project)}</span>` : `<span class="muted mono">${folderEnd(folder)}</span>`;
  return `<tr class="${isStale(server) ? "stale" : ""}">
    <td><span class="pill ${color}" title="${esc(why)}">${label}</span></td>
    <td>${portLinks(ports)}</td><td>${esc(kind)}</td><td>${owner}</td>
    <td class="muted">${hours} h</td><td class="muted">pid ${pid}</td></tr>`;
}
function containerRow({ ports, name, count, folder, age }) {
  return `<tr><td>${pill("p-mute", "docker")}</td><td>${portLinks(ports)}</td>
    <td>${esc(name)}${count > 1 ? ` <span class="muted">\xD7${count}</span>` : ""}</td>
    <td class="muted mono">${folderEnd(folder)}</td><td class="muted">${esc(age)}</td><td></td></tr>`;
}
function createServices({ confirm, alert, clicks }) {
  const { perform, busy } = clicks;
  function renderServices({ services: servers = [], docker = [] }) {
    const stale = servers.filter(isStale).length;
    const containers = docker.reduce((sum, group) => sum + group.count, 0);
    const cleanup = stale ? `<button class="relbtn" data-cleanup ${busy("freeports") ? "disabled" : ""}>${DOT}Free ${plural(stale, "stale port")}</button>` : pill("p-ok", "no stale dev servers");
    const noServer = '<tr><td colspan=6 class="muted">No local dev server is running.</td></tr>';
    document.getElementById("services").innerHTML = `<div class="card svc">
      <div class="svchead">
        <span>${plural(servers.length, "dev server")} \xB7 ${plural(containers, "Docker container")}</span>
        ${cleanup}</div>
      <table>${servers.map(serverRow).join("") || noServer}${docker.map(containerRow).join("")}</table></div>`;
  }
  onClick("[data-cleanup]", async () => {
    if (!await confirm("Stop the stale development servers listed here?", "Free ports")) return;
    const result = await perform("freeports", "Stopping\u2026", "/freeports");
    if (result) await alert(result.text);
  });
  return { renderServices };
}

// ../bin/ui/shots.js
function createShots({ localStorage, shotAttribute }) {
  const closed = new Set(JSON.parse(localStorage.getItem("shotsClosed") || "[]"));
  document.addEventListener("toggle", (e) => {
    if (!e.target.matches("details.shotbox")) return;
    const { open, dataset: { sk: key } } = e.target;
    if (open) closed.delete(key);
    else closed.add(key);
    localStorage.setItem("shotsClosed", JSON.stringify([...closed]));
  }, true);
  function shotTiles(project, item) {
    return (item._shots || []).map((file) => {
      const url = "/shot?f=" + encodeURIComponent(`${project.id}/screenshots/${item.Item}/${file}`);
      const name = file.split("/").pop().replace(/\.\w+$/, "").replace(/^\d+[-_]/, "").replace(/[-_]/g, " ");
      const caption = esc(name);
      return `<a href="${url}" data-cap="${caption}"><img loading="lazy" ${shotAttribute}="${url}" alt="${caption}"><span>${caption}</span></a>`;
    }).join("");
  }
  function shotHeading(item) {
    return [
      "Screenshots",
      item._shots.length,
      item._shot_run && esc(item._shot_run.replace("run-", "run ")),
      item._shot_pending && "a new run is being taken"
    ].filter(Boolean).join(" \xB7 ");
  }
  function shotBox(project, item) {
    const key = project.id + "/" + item.Item;
    return `<details class="sub shotbox" data-sk="${esc(key)}" ${closed.has(key) ? "" : "open"}>
      <summary><h4>${shotHeading(item)}</h4></summary>
      <div class="shots">${shotTiles(project, item)}</div></details>`;
  }
  let shown = [], at = 0;
  onClick(".shots a[data-cap]", (link3, e) => {
    e.preventDefault();
    shown = [...link3.closest(".shots").querySelectorAll("a")];
    at = shown.indexOf(link3);
    showShot();
    lightbox().classList.add("on");
  });
  function lightbox() {
    const existing = document.getElementById("lightbox");
    if (existing) return existing;
    const box = document.createElement("div");
    box.id = "lightbox";
    box.onclick = () => box.classList.remove("on");
    document.addEventListener("keydown", (e) => {
      if (!box.classList.contains("on")) return;
      if (e.key === "Escape") box.classList.remove("on");
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!step) return;
      e.preventDefault();
      stepShot(step);
    });
    document.body.appendChild(box);
    return box;
  }
  function stepShot(step) {
    at = (at + step + shown.length) % shown.length;
    showShot();
  }
  function showShot() {
    const box = lightbox(), caption = esc(shown[at].dataset.cap);
    box.innerHTML = `<button class="lbnav prev" aria-label="Previous">\u2039</button>
      <div class="lbimage"><img alt="${caption}"></div>
      <button class="lbnav next" aria-label="Next">\u203A</button>
      <div class="lbtools"><button class="lbzoom">Zoom in</button>
        <span>${caption} \xB7 ${at + 1} / ${shown.length}</span><button>Close</button></div>`;
    const source = shown[at].querySelector("img"), image = box.querySelector("img");
    if (source.dataset.shot && !source.src)
      source.addEventListener("load", () => {
        image.src = source.src;
      }, { once: true });
    else image.src = source.src || shown[at].href;
    const zoom = box.querySelector(".lbzoom");
    function toggleZoom() {
      zoom.textContent = box.querySelector(".lbimage").classList.toggle("zoom") ? "Fit" : "Zoom in";
    }
    const inside = (el, run) => {
      el.onclick = (e) => {
        e.stopPropagation();
        run();
      };
    };
    inside(zoom, toggleZoom);
    inside(image, toggleZoom);
    inside(box.querySelector(".prev"), () => stepShot(-1));
    inside(box.querySelector(".next"), () => stepShot(1));
  }
  return { shotTiles, shotHeading, shotBox };
}

// ../bin/ui/tabs.js
var activeItems = ({ active_count: count, items }) => count ?? items.length;
function createTabs({ location }) {
  const nav = document.getElementById("tabs");
  const list2 = nav.querySelector(".tablist"), picker = nav.querySelector("select");
  picker.onchange = () => {
    location.hash = picker.value;
  };
  function fit() {
    const tooWide = list2.childElementCount > 1 && list2.scrollWidth > list2.clientWidth;
    list2.parentElement.classList.toggle("compact", tooWide);
  }
  new ResizeObserver(fit).observe(list2);
  function trackerLink({ id, name, tracker_url: url }) {
    const label = id === name ? "" : esc(id);
    return url ? link2(url, (label || "Tracker") + " \u2197", "", "Open in tracker") : label;
  }
  function tab(project, needs, selected) {
    const { id, name, workers } = project, active = activeItems(project);
    const pending = new Set(needs.filter((need) => need.project === id).map((need) => need.item || need.id)).size;
    const running = workers.filter((w) => !w.idle).length;
    const label = esc([name, active && plural(active, "item"), running && plural(running, "agent"), pending && pending + " pending"].filter(Boolean).join(" \xB7 "));
    return `<a class="tab ${selected ? "on" : ""}" href="#${encodeURIComponent(id)}" aria-label="${label}"
      title="${label}" ${selected ? 'aria-current="page"' : ""}>
      ${esc(name)}${active ? `<span class="count">${active}</span>` : ""}${pending ? `<span class="tc warn">${pending}</span>` : ""}</a>`;
  }
  let shown = "";
  function renderTabs(projects, needs, current) {
    const active = projects.find((project) => project.id === current);
    nav.hidden = !active;
    if (!active) return;
    const tracker = trackerLink(active);
    const tabs = projects.length === 1 ? `<h2>${esc(active.name)}</h2>` : projects.map((project) => tab(project, needs, project === active)).join("");
    if (tracker + tabs === shown) return;
    shown = tracker + tabs;
    nav.querySelector(".project-ref").innerHTML = tracker;
    list2.innerHTML = tabs;
    picker.replaceChildren(...[...list2.querySelectorAll("a")].map((a) => {
      const option = document.createElement("option");
      option.textContent = a.title;
      option.value = a.getAttribute("href");
      option.selected = a.classList.contains("on");
      return option;
    }));
    fit();
  }
  return { renderTabs };
}

// ../bin/ui/dashboard.js
var byId = (id) => document.getElementById(id);
var show = (id, visible) => {
  byId(id).style.display = visible ? "" : "none";
};
var STAT_ICONS = {
  needs: "M3 13l3-9h12l3 9v6H3z M3 13h5l2 3h4l2-3h5",
  agents: "M3 12h4l3-8 4 16 3-8h4",
  items: "M4 5h16v14H4z M4 10h16 M4 15h16 M9 5v14",
  prs: "M6 8a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M6 8v8 M6 21a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M18 21a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M18 16V9q0-3-3-3h-4m3-3-3 3 3 3"
};
var NEED_LABEL = { deploy: "deploy approval", deploy_failed: "deploy failed", ask: "Decision", watchdog: "watchdog" };
var isReviewNeed = (need) => need.project === "REVIEWS" || !need.project && /\breview-\d+|\bREVIEWS\b|Review ready/i.test(need.text);
var isReleaseNeed = (need) => /^deploy/.test(need.kind) || /\brelease/i.test(need.text || "");
function start({ fetch, confirm, alert, localStorage, location, interval, shotAttribute }) {
  let lastData, pageVersion;
  const snapshot = () => lastData;
  const redraw = () => {
    if (lastData) keepTyping(() => renderBoard(lastData));
  };
  const clicks = createClicks({ fetch, redraw });
  const links = createLinks();
  const steps = createPipeline();
  const shots = createShots({ localStorage, shotAttribute });
  const { isOpen, forgetAnswered, resolveBox, keepTyping } = createReplies({ post: clicks.post, redraw, snapshot });
  const { projectHtml, taskTitle } = createProjects({ links, steps, shots });
  const { renderReviews } = createReviews({ confirm, snapshot, links, clicks, shots });
  const { renderReleases } = createReleases({ confirm, snapshot, links, clicks });
  const { renderServices } = createServices({ confirm, alert, clicks });
  const { renderTabs } = createTabs({ location });
  const renderReviewCheck = reviewCheck(fetch);
  function currentView({ areas }) {
    const views = ["history", areas?.team_reviews === "on" && "reviews", areas?.releases === "on" && "releases"];
    const saved = localStorage.getItem("view");
    return views.includes(saved) ? saved : "projects";
  }
  onClick(".views a", (a, e) => {
    e.preventDefault();
    localStorage.setItem("view", a.dataset.view);
    redraw();
  });
  function currentProject(projects) {
    const wanted = decodeURIComponent(location.hash.slice(1)) || localStorage.getItem("project");
    return projects.find((project) => project.id === wanted) || projects[0];
  }
  window.addEventListener("hashchange", () => {
    localStorage.setItem("project", decodeURIComponent(location.hash.slice(1)));
    redraw();
  });
  onClick('a[href^="/agent?"], a[href^="/open?"], a[href^="/sim?"], a[href^="/testtab?"]', async (a, e) => {
    e.preventDefault();
    if (a.querySelector(".spin")) return;
    a.insertAdjacentHTML("afterbegin", SPIN);
    try {
      const response = await clicks.post(a.getAttribute("href"));
      if (!response.ok) await alert(await response.text() || "Orca could not open it");
    } catch (error) {
      await alert("Mission Control did not answer: " + error);
    } finally {
      a.querySelector(".spin")?.remove();
    }
  });
  function renderBoard(data) {
    links.setRepos(data.repos);
    renderMode(data);
    byId("startup").hidden = !data.local_only;
    if (data.local_only) return renderStartup(data.projects);
    const view = currentView(data), reviews = data.projects.find((project) => project.id === "REVIEWS");
    renderNavigation(view, reviews);
    const open = (data.needs || []).filter(isOpen);
    const projects = view === "reviews" ? [reviews].filter(Boolean) : view === "projects" ? data.projects.filter((p) => p.id !== "REVIEWS" && p.show_tab !== false) : [];
    const needs = {
      projects: open.filter((need) => !isReviewNeed(need)),
      reviews: open.filter(isReviewNeed),
      releases: open.filter(isReleaseNeed),
      history: []
    }[view];
    renderCap(data.usage);
    renderStats(projects, needs);
    byId("needs").innerHTML = needs.map((need) => needCard(data, need)).join("") || `<div class="allclear">\u2713 ${view === "releases" && open.length ? `Nothing about releases needs you. ${plural(open.length, "other item")} in Projects.` : "Nothing needs you right now."}</div>`;
    renderServices(data);
    renderActions(data.actions || []);
    if (view === "projects") renderProject(projects, needs);
    else byId("projects").replaceChildren();
    if (view === "reviews") {
      renderReviewCheck(data);
      renderReviews(reviews);
    }
    if (view === "releases") renderReleases();
    if (view === "history") renderHistory(data.history || []);
    disableControls(data);
  }
  function renderNavigation(view, reviews) {
    for (const a of document.querySelectorAll(".views a")) {
      const current = a.dataset.view === view;
      a.classList.toggle("on", current);
      if (current) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    }
    byId("revcount").textContent = reviews?.items.filter((item) => isReady(item.Phase)).length || "";
    for (const id of ["reviews", "releases", "history"]) show(id, view === id);
    for (const id of ["tabs", "projects", "actions-sec"]) show(id, view === "projects");
    show("stats", ["projects", "reviews"].includes(view));
  }
  function renderMode({ areas, writes = {}, dry, read_only: readOnly }) {
    show("nav-reviews", areas?.team_reviews === "on");
    show("nav-releases", areas?.releases === "on");
    byId("dry").style.display = dry ? "block" : "none";
    const mode = byId("mode"), kinds = Object.entries(writes);
    const allowed = kinds.filter(([, value]) => value === "on").map(([kind]) => kind);
    mode.style.display = "";
    mode.textContent = dry ? "Preview" : readOnly ? "Starting\u2026" : "Autonomous \xB7 " + allowed.join(", ");
    mode.className = "pill " + (dry || readOnly ? "p-warn" : "p-info");
    mode.title = "Write kinds in config.toml [writes]: " + kinds.map((pair) => pair.join(" ")).join(", ");
  }
  function renderStartup(projects) {
    const cards = projects.map(({ name, items }) => `<div class="card"><h3>${esc(name)}</h3>
      ${items.map((item) => `<div>${esc(item.Item)} ${pill("p-mute", item.Phase)}</div>`).join("")}</div>`);
    byId("startup").innerHTML = '<h2>Local projects</h2><p class="muted">Checking agents, pull requests and releases\u2026</p>' + cards.join("");
  }
  function renderCap(usage) {
    byId("cap").style.display = usage?.cap ? "block" : "none";
    if (usage?.cap) byId("cap").textContent = `Usage cap: 5-hour window at ${usage.five_hour}% (cap at ${usage.cap_at}%). No new work starts until it drops.`;
  }
  function renderStats(projects, needs) {
    const total = (count) => projects.reduce((sum, project) => sum + count(project), 0);
    const stat = (icon, label, count, kind = "") => `<div class="stat ${kind}"><div class="n">${count}</div>
      <div class="l"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="${STAT_ICONS[icon]}"/></svg>${label}</div></div>`;
    byId("stats").innerHTML = stat("needs", "Needs you", needs.length, needs.length ? "alert" : "") + stat("agents", "Agents running", total((p) => p.workers.filter((w) => !w.idle).length)) + stat("items", "Items", total(activeItems)) + stat("prs", "Open PRs", total((p) => p.prs.filter((pr) => pr.state === "OPEN").length));
  }
  function needCard(data, need) {
    const project = data.projects.find((p) => p.id === need.project);
    const item = project?.items.find((i) => i.Item === need.item);
    const state = need.phase ? words(need.phase) : NEED_LABEL[need.kind];
    const title = need.item && (item ? taskTitle(project, item) : itemTitle(need.item));
    const prs = item ? links.prNumbers(item.PR).map((number) => links.prPill(number, project.repo)).join("") : "";
    const lines = [need, ...need.extra].map(({ text, link: url }) => `<div class="nw">${links.linkify(text)} ${links.needLink(url)}</div>`);
    return `<div class="need"><div class="nb">
      ${need.project_name ? pill("p-mute", need.project_name) : ""} ${title ? `<b>${esc(title)}</b>` : ""}
      ${state ? pill(need.kind === "deploy_failed" ? "p-bad" : "p-warn", state) : ""}
      ${prs}${links.orcaLink(need.path)}
      <div class="talkrow">${links.talkLinks(data, project, item)}</div>
      ${lines.join("")}
      ${need.test && item ? links.humanTestLinks(project, item) : ""}
      ${resolveBox(need)}</div></div>`;
  }
  function renderProject(projects, needs) {
    const current = currentProject(projects);
    renderTabs(projects, needs, current?.id);
    byId("projects").innerHTML = current ? projectHtml(current) : '<div class="empty card">No active work. Released items are in History.</div>';
  }
  function renderActions(actions) {
    const rows = actions.map(({ at, kind, argv = [], item, exit_code: code, undo }) => `<tr>
      <td class="muted mono">${esc(String(at || "").replace("T", " ").slice(0, 16))}</td>
      <td>${pill("p-mute", kind)}</td><td class="mono">${esc(argv.join(" ").slice(0, 120))}</td><td>${esc(item)}</td>
      <td class="muted">${code ? pill("p-bad", "exit " + code) : ""} ${esc(undo)}</td></tr>`);
    byId("actions").innerHTML = rows.length ? `<div class="card"><table>${rows.join("")}</table></div>` : '<div class="card muted">No outside write yet.</div>';
  }
  function historyRow({ item, prs, issues, pending, done }, repo) {
    const state = pending ? pill("p-warn", "Released \xB7 verification pending") : done ? "\xB7 finished " + esc(done) : "";
    return `<div class="relpr"><div>
      <div class="t">${esc(itemTitle(item))} ${prs.map((number) => links.prNum(number, repo)).join(" ")}</div>
      <div class="m">${issues.map((key) => links.issueLink(key, repo, "")).join(", ")} ${state}</div></div></div>`;
  }
  function renderHistory(projects) {
    byId("histlist").innerHTML = projects.map(({ name, active, tracker_url: tracker, items, repo }) => `<div class="card rel"><div class="relhead"><h3>${esc(name)}</h3>
        ${active ? pill("p-info", "active") : pill("p-mute", "closed")}
        ${tracker ? link2(tracker, "Tracker \u2197", "pill p-mute") : ""}</div>
      ${items.map((row) => historyRow(row, repo)).join("")}</div>`).join("") || '<div class="card muted">Nothing finished yet.</div>';
  }
  function disableControls({ writes, dry, syncing }) {
    if (writes?.approval === "off") for (const button of document.querySelectorAll(".approve button")) {
      button.disabled = true;
      button.textContent = "PR approvals disabled";
      button.title = "The approval switch is off in [writes].";
    }
    const controls = ".approve textarea, .approve button, [data-cleanup], [data-latest], [data-upto], [data-rollback]";
    if (dry || syncing) for (const control of document.querySelectorAll(controls)) control.disabled = true;
  }
  function renderStatus({ at, dry, syncing, watchdogAt, errors, local_only: localOnly }) {
    const now = Date.now() / 1e3, stamp = new Date(at * 1e3);
    const stale = !(at > 0) || now - at > 90;
    const late = !dry && watchdogAt && now - watchdogAt > 600;
    const missing = !dry && watchdogAt === null;
    const failed = Object.keys(errors || {}).filter((source) => source !== "usage");
    const status = syncing ? "Refreshing\u2026" : stale ? "Stale" : late ? "Watchdog overdue" : missing ? "Watchdog unverified" : failed.length ? "Partial" : "Live";
    const when = syncing ? "Saved " + stamp.toLocaleString() : stamp.toLocaleTimeString();
    byId("dot").classList.toggle("stale", status !== "Live");
    byId("updated").textContent = status + (at && !localOnly ? " \xB7 " + when : "");
    byId("updated").title = [
      syncing && "Showing a read-only preview. Actions resume after refresh.",
      stale && "No fresh dashboard data in 90 seconds.",
      late && "Last watchdog check " + new Date(watchdogAt * 1e3).toLocaleTimeString(),
      missing && "No watchdog check recorded for this home.",
      failed.length && "Unavailable sources: " + failed.join(", ")
    ].filter(Boolean).join(" ");
    byId("err").style.display = "none";
  }
  function renderOffline(error) {
    byId("dot").classList.add("stale");
    byId("updated").textContent = "Offline";
    byId("err").textContent = "Could not refresh Mission Control: " + error;
    byId("err").style.display = "block";
  }
  async function refresh() {
    try {
      const response = await fetch("/api", { cache: "no-store" });
      if (response.status === 503) {
        byId("updated").textContent = "Loading projects and pull requests\u2026";
        byId("dot").classList.add("stale");
        return;
      }
      if (!response.ok) throw Error("HTTP " + response.status);
      const data = await response.json();
      if (pageVersion && data.version && data.version !== pageVersion && location.reload) return location.reload();
      pageVersion ||= data.version;
      if (data.phase_table) steps.setTable(data.phase_table);
      forgetAnswered(data.needs || []);
      lastData = data;
      redraw();
      renderStatus(data);
    } catch (error) {
      renderOffline(error);
    }
  }
  refresh();
  interval(refresh, 15e3);
  return { refresh, redraw, renderMarkdown };
}

// <stdin>
function mount(platform) {
  document.title = "Mission Control";
  const style = document.createElement("style");
  style.textContent = `:root {
  color-scheme:light dark;
  --bg:#f6f7fa;--card:#fff;--soft:#f0f3f7;--fg:#192334;--text:#364255;--muted:#58667b;
  --line:#dfe4ec;--edge:#c9d1de;--accent:#315ab8;--accent-soft:#eaf0ff;--action:#335fc9;--on-action:white;
  --ok:#167155;--ok-soft:#e4f6ed;--warn:#805700;--warn-soft:#fff3bf;--bad:#b03140;--bad-soft:#ffebed;
  --info:var(--accent);--info-soft:var(--accent-soft);--radius:10px;
}
@media (prefers-color-scheme:dark) {
  :root {
    --bg:#101216;--card:#181b21;--soft:#22262e;--fg:#f0f2f6;--text:#c7cdd8;--muted:#9ba5b6;
    --line:#2c313b;--edge:#404858;--accent:#9ab7ff;--accent-soft:#232f49;--action:#aac2ff;--on-action:#102043;
    --ok:#80cead;--ok-soft:#1c342e;--warn:#ffd45c;--warn-soft:#3b3219;--bad:#ff929d;--bad-soft:#42232b;
  }
}
*{box-sizing:border-box}
body{
  margin:0;color:var(--fg);background:var(--bg);
  font:14px/1.5 -apple-system,BlinkMacSystemFont,"Inter",system-ui,sans-serif;
  overflow-wrap:anywhere;-webkit-font-smoothing:antialiased
}
a{color:inherit;text-decoration:none}
a:hover{text-decoration:underline}
button,input,textarea,select{font:inherit;color:inherit}
button,summary{cursor:pointer}
button:disabled{opacity:.55;cursor:default}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
svg{display:block;flex:none}
.wrap{max-width:1260px;margin:auto;padding:0 clamp(16px,3vw,40px) 48px}
.wrap:has(#startup:not([hidden])) > :not(header,#startup,#err),
.wrap:has(#startup:not([hidden])) .views{display:none!important}
h1,h2,h3,h4,b,strong{font-weight:600}
h1,h2,h3,h4{margin:0;line-height:1.35;letter-spacing:-.02em}
h1{font-size:18px;white-space:nowrap;letter-spacing:-.035em}
h2{font-size:16px;margin-bottom:12px}
.review-heading{display:flex;align-items:center;gap:8px 14px;flex-wrap:wrap;margin-bottom:12px}
.review-heading h2{margin:0 auto 0 0}
.review-heading #check-status{order:1;flex-basis:100%}
#check-status:empty{display:none}
h3{font-size:16px}
section,.project{margin-bottom:28px}
.muted,.empty,.m,.w{color:var(--muted);font-size:13px}
header,.views,.updated,.views a,.top,.relhead,.testrow,.agent,.pr,.plans,.live,.svchead,.talkrow,
.resolve,.acts,.approve,.rel .latest{
  display:flex;align-items:center;gap:8px;flex-wrap:wrap
}
header{gap:10px;min-height:74px;padding:14px 0;margin-bottom:22px;border-bottom:1px solid var(--line)}
.logo{
  width:31px;height:31px;border-radius:9px;display:grid;place-items:center;background:var(--action);
  color:var(--on-action)
}
.views{margin-left:clamp(6px,2.4vw,36px);gap:3px}
.views a{
  justify-content:center;flex-wrap:nowrap;color:var(--muted);font-size:13px;font-weight:550;
  padding:7px 12px;gap:7px;border-radius:7px;text-decoration:none
}
.views a:hover{color:var(--fg);background:var(--soft)}
.views a.on{background:var(--accent-soft);color:var(--accent)}
.tc:empty{display:none}
.tc{
  border-radius:5px;font:550 11px/18px -apple-system,system-ui,sans-serif;padding:0 6px;
  background:var(--soft);color:var(--text);font-variant-numeric:tabular-nums
}
.updated{margin-left:auto;font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap}
.dot,.ad{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--ok);flex:none}
.dot.stale,.ad.other{background:var(--warn)}
.stats{
  display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border:1px solid var(--line);
  border-radius:var(--radius);background:var(--card);margin-bottom:26px;padding:16px 0
}
.stat{padding:0 clamp(14px,2vw,26px);display:flex;flex-direction:column-reverse;gap:7px}
.stat+.stat{border-left:1px solid var(--line)}
.stat .n{font-weight:600;letter-spacing:-.04em;font-size:26px;line-height:1.1;font-variant-numeric:tabular-nums}
.stat .l{display:flex;align-items:center;gap:7px;font-size:12.5px;font-weight:500;color:var(--muted)}
.stat.alert svg{color:var(--warn)}
.card,.box,.needs{background:var(--card);border:1px solid var(--line);border-radius:var(--radius)}
.card,.box,.need{padding:17px 19px}
.card{margin-bottom:12px}
.need+.need{border-top:1px solid var(--line)}
.need .nb{display:flex;flex-wrap:wrap;gap:8px;align-items:center;min-width:0}
.need b{letter-spacing:-.01em}
.need .nw{flex-basis:100%;font-size:13px;line-height:1.6;color:var(--text)}
.talkrow{margin-left:auto}
.talkrow:empty,.rstate:empty,.acts:empty{display:none}
.allclear{padding:12px 16px;color:var(--muted);font-size:13px}
.resolve{flex-basis:100%;margin-top:4px}
.resolve input,.approve textarea{
  flex:1;min-width:0;padding:7px 11px;font-size:13px;line-height:18px;border:1px solid var(--line);
  background:var(--bg);border-radius:7px
}
::placeholder{color:var(--muted)}
.resolve input:focus,.approve textarea:focus{outline:2px solid var(--accent-soft);border-color:var(--accent)}
.rstate{color:var(--muted);font-size:12px}
.resolve .rstate{flex-basis:100%;font-size:11.5px;color:var(--muted)}
.reply-action{position:relative;display:inline-flex}
.reply-tip{
  position:absolute;z-index:3;right:0;bottom:calc(100% + 6px);width:min(252px,calc(100vw - 56px));
  padding:9px 11px;background:var(--soft);border:1px solid var(--edge);border-radius:8px;
  box-shadow:0 4px 16px #0002;color:var(--fg);font-size:12px;visibility:hidden
}
.reply-action:is(:hover,:focus-within) .reply-tip{visibility:visible}
.resolve .respond{background:var(--action);color:var(--on-action);border-color:transparent}
.resolve .respond:hover:not(:disabled){color:var(--on-action);filter:brightness(1.08)}
button,.testbtn,.relbtn{
  display:inline-flex;align-items:center;justify-content:center;gap:6px;
  border:1px solid var(--edge);background:var(--soft);font-size:12.5px;font-weight:550;
  line-height:18px;padding:7px 12px;border-radius:7px;text-decoration:none;white-space:nowrap
}
button:not(:disabled):hover,.testbtn:hover,.relbtn:hover{
  border-color:var(--accent);color:var(--accent);text-decoration:none
}
.approve button,.rel button.go,.testbtn{background:var(--action);border-color:transparent;color:var(--on-action)}
.approve button:hover:not(:disabled),.rel button.go:hover:not(:disabled),.testbtn:hover{
  color:var(--on-action);filter:brightness(1.08)
}
.relbtn,.rel button.back{background:var(--warn-soft);color:var(--warn);border-color:transparent}
.rel button.back:hover:not(:disabled){color:var(--warn)}
.relbtn,.testbtn{white-space:normal;max-width:100%}.relbtn .dot{background:currentColor}
.relbtn.bad,.err{background:var(--bad-soft);color:var(--bad)}
.err{display:none;padding:12px;margin-bottom:16px;border-radius:8px}
#dry{background:var(--warn-soft);color:var(--warn)}
.spin{
  display:inline-block;width:.9em;height:.9em;border:2px solid currentColor;
  border-right-color:transparent;border-radius:50%;vertical-align:-.1em;margin-right:6px
}
@media(prefers-reduced-motion:no-preference){.spin{animation:spin .85s linear infinite}}
@keyframes spin{to{transform:rotate(360deg)}}

/* Keep the project links measurable while the smaller picker is in use. */
.tabs{display:flex;align-items:center;gap:16px;margin-bottom:14px;border-bottom:1px solid var(--line)}
.tabs[hidden]{display:none}
.switcher{position:relative;min-width:0;flex:1}
.tablist{display:flex;gap:22px;overflow:hidden}
.tab{
  display:flex;align-items:center;gap:6px;flex:none;white-space:nowrap;padding:8px 0;
  border-bottom:2px solid transparent;color:var(--muted);font-size:12.5px;font-weight:500
}
.tab:hover{text-decoration:none;color:var(--fg)}.tab:focus-visible{outline-offset:-2px}
.tab.on{color:var(--accent);border-color:var(--accent);font-weight:600}
.tc.warn{background:var(--warn-soft);color:var(--warn)}
.tab .count{font-variant-numeric:tabular-nums}
.tab .tc{font-size:11px;line-height:16px;min-width:16px;text-align:center;padding:0 4px;border-radius:5px}
.switcher select{
  display:none;width:100%;max-width:320px;background:var(--card);color:var(--fg);
  border:1px solid var(--edge);padding:6px 9px;border-radius:7px;cursor:pointer;font-size:13px;
  font-weight:550
}
.switcher.compact .tablist{position:absolute;inset-inline:0;visibility:hidden}
.switcher.compact select{display:block}
.tabs:has(.compact),.tabs:has(h2){border:0}
.tabs h2{margin:0}
.project-ref{max-width:35%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px;color:var(--muted)}
.project-ref:empty{display:none}
.project-ref a:hover{color:var(--accent)}
.pid,.ws,.sha,.mono,.issue .k,.port{font:12px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--muted)}
.boxes{display:grid;gap:14px;grid-template-columns:minmax(0,1fr)}
.box{display:flex;flex-direction:column;gap:10px}
.box .name{flex:1 1 270px;font-size:15px;font-weight:600;letter-spacing:-.015em}
.box .sub{border-top:1px solid var(--line);padding-top:12px}
.box h4,.dg .gh{
  margin:0 0 7px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;
  letter-spacing:.055em
}
.wait,.latest,.blockers{font-size:13px;color:var(--text)}
.latest time{color:var(--muted);margin-right:6px}
.blockers b{color:var(--fg)}
.now-cap{color:var(--muted);font-size:12px}
.dstep{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:10px;margin-top:6px}
.dg .gh{border-top:3px solid var(--line);padding-top:9px}
.dg.done .gh{border-color:var(--edge)}
.dg.now .gh{color:var(--accent);border-color:var(--accent)}
.gn{display:grid;gap:4px}
.dn{display:flex;gap:6px;align-items:baseline;color:var(--muted);font-size:12px;line-height:1.4}
.node{
  display:grid;place-items:center;align-self:flex-start;border-radius:50%;margin-top:3px;width:11px;
  height:11px;border:1px solid var(--edge);flex:none;font-size:9px;font-weight:700;line-height:1
}
.dn.done{color:var(--text)}
.dn.done .node{border:0;background:var(--line);color:var(--text);font-size:10px}
.dn.now{color:var(--accent);font-weight:600}
.dn.now .node{background:currentColor;border:2px solid var(--card);outline:1px solid currentColor}
.dn.blocked,.dn.failed,.dn.missed{color:var(--warn)}
.dn.failed{color:var(--bad)}
.dn:is(.blocked,.failed,.missed) .node{border-color:currentColor}
.dn.skipped .node,.dn.missed .node{border-style:dashed}
.dn.skipped .lab{text-decoration:line-through}
.dn.skipped .node:after,.dn.missed .node:after{content:'';width:5px;height:1px;background:currentColor}
.grid{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:24px}
.grid>*{min-width:0}
.agent{padding:9px 0}
.agent+.agent{border-top:1px solid var(--line)}
.agent .t{font-weight:550;font-size:13px}
.agent .w{font-size:12px}
.issues{display:grid;gap:7px}
.issue{display:flex;align-items:center;gap:8px;font-size:13px;min-width:0}
.issue .ti{flex:1;text-overflow:ellipsis;overflow:hidden;white-space:nowrap}
.issue.done .ti{color:var(--muted)}
.log{list-style:none;padding:0;margin:0 0 0 4px;border-left:1px solid var(--line)}
.log li{position:relative;padding:0 0 12px 15px;color:var(--text);font-size:13px}
.log li:before{
  content:'';position:absolute;left:-4px;top:6px;width:7px;height:7px;border-radius:50%;
  background:var(--edge)
}
.log time{font-weight:500;margin-right:7px;color:var(--muted);font-variant-numeric:tabular-nums}
.pill{
  display:inline-flex;align-items:center;gap:4px;max-width:100%;padding:2px 7px;border-radius:5px;
  font-size:11.5px;font-weight:550;line-height:1.55;color:var(--text);background:var(--soft)
}
.p-accent,.p-info,.sp{color:var(--accent);background:var(--accent-soft)}
.p-mute{color:var(--muted)}
.p-ok{color:var(--ok);background:var(--ok-soft)}
.p-warn{color:var(--warn);background:var(--warn-soft)}
.p-bad{color:var(--bad);background:var(--bad-soft)}
a.pill,.lnk,.sha,.port,.rel .m a,.guide a,.rev .files a{color:var(--accent);font-weight:500}
a.pill{background:transparent;padding:0;font-size:12.5px}
.lab:first-letter{text-transform:uppercase}
a.pill.p-mute,.talkrow a{color:var(--text)}
a.pill:hover{color:var(--accent)}
.pr{gap:6px}.prtitle{display:block;color:var(--text);font-size:13px;margin:5px 0 8px}
.svc,#actions .card{overflow-x:auto}
.svc table,#actions table{width:100%;border-collapse:collapse;font-size:13px;min-width:610px}
.svc td,#actions td{padding:9px 8px;border-top:1px solid var(--line);vertical-align:middle}
.svc td .pill,#actions .pill{white-space:nowrap;max-width:none}
.svc .port{margin-right:4px}
.svc .mono{font-size:11.5px}
.svc tr.stale td{background:var(--warn-soft)}
.svchead{justify-content:space-between;margin-bottom:12px}

/* Review, release and history details */
.rev .revsum,.shotbox>summary{list-style:none}
.rev .revsum::-webkit-details-marker,.shotbox>summary::-webkit-details-marker{display:none}
.rev .revsum .t:before,.shotbox>summary h4:before{content:'\u25B8 ';color:var(--muted)}
.rev[open] .revsum .t:before,.shotbox[open]>summary h4:before{content:'\u25BE '}
.rev .t{font-size:15px;font-weight:600}
.rev .m,.rel .m{margin-top:4px;color:var(--muted);font-size:12.5px}
.rev .acts{column-gap:14px;margin:12px 0}
.rev .acts .testrow{display:contents}
.rev details,.rev .approve{border-top:1px solid var(--line);margin-top:10px;padding-top:10px}
.rev summary,.rel summary{font-weight:550;color:var(--text)}
.rev details[open]>summary{margin-bottom:10px}
.rev .review-more{border:0;background:none;color:var(--accent);padding:8px 0 2px;font-size:13px;font-weight:550}
.rev .review-more:hover{text-decoration:underline}
.rev .shots a[hidden]{display:none}
.rev .guide{line-height:1.6;color:var(--text)}
.guide :is(h1,h2,h3){font-size:15px;margin:12px 0 6px;white-space:normal;color:var(--fg)}
.guide code,.rev .files{font:12px/1.6 ui-monospace,Menlo,monospace}
.guide code{background:var(--soft);border-radius:4px;padding:2px 4px}
.guide pre,.guide table{overflow:auto;max-width:100%;display:block}
.guide img{max-width:100%}
.guide table{border-collapse:collapse;font-size:13px;overflow-wrap:normal}
.guide td,.guide th{padding:8px 10px;border:1px solid var(--line);text-align:left;vertical-align:top}
.guide th{background:var(--soft);white-space:nowrap}
.guide td{min-width:72px}
.revhead{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;flex-wrap:wrap}
.revhead>div{flex:1 1 340px}
.rev .add,.verdict.ok,.rstate.ok{color:var(--ok)}
.rev .del,.verdict.bad,.rstate.bad{color:var(--bad)}
.rev .approve textarea{min-width:min(100%,240px);height:36px}
.rev .since,.rel .warn{
  background:var(--warn-soft);color:var(--warn);padding:10px;border-radius:7px;margin:8px 0;
  font-size:13px
}
.rev .appr{margin-right:5px}
.rev .verdict{margin:6px 0;font-weight:600}
.shotbox>summary h4{margin:0}
.shotbox[open]>summary{margin-bottom:10px}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(168px,100%),1fr));align-items:start;gap:12px}
.shots a{
  display:grid;grid-template-columns:minmax(0,1fr);gap:5px;color:var(--muted);font-size:12px;
  text-decoration:none
}
.shots img{
  width:100%;height:auto;aspect-ratio:auto 16/10;object-fit:contain;border-radius:7px;
  border:1px solid var(--line)
}
.shots a:hover img{border-color:var(--accent)}
.shots span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#lightbox{
  position:fixed;inset:0;background:#080a0fea;display:none;flex-direction:column;align-items:center;
  justify-content:center;gap:10px;z-index:50;cursor:zoom-out;padding:22px;color:white
}
#lightbox.on{display:flex}
.lbimage{min-height:0;width:100%;overflow:auto;flex:1}
.lbimage img{width:100%;height:100%;object-fit:contain;cursor:zoom-in}
.lbimage.zoom img{width:auto;height:auto;min-width:100%;min-height:100%;cursor:zoom-out}
.lbtools{display:flex;align-items:center;gap:12px;font-size:12px;text-align:center}
.lbtools button{flex:none}
body:has(#lightbox.on){overflow:hidden}
.lbnav{
  background:#242934;color:white;border:1px solid #444d5e;position:fixed;top:50%;
  transform:translateY(-50%);width:46px;height:46px;border-radius:50%;font-size:28px
}
.lbnav.prev{left:16px}.lbnav.next{right:16px}
.relhead{margin-bottom:12px}
.relhead .jump{margin-left:auto;background:none;border:0;color:var(--accent);padding:0}
.rel .live,.rel .latest{font-size:13px;color:var(--text);margin:8px 0}
.rel .latest{margin:12px 0}
.relpr{
  display:grid;grid-template-columns:minmax(0,1fr) auto;gap:5px 12px;padding:12px 0;
  border-top:1px solid var(--line)
}
.relpr.ships{background:var(--accent-soft);box-shadow:inset 3px 0 var(--accent);padding-left:12px}
.relpr .t{font-weight:550;font-size:13.5px}
.relpr .why{max-width:260px;color:var(--muted);text-align:right;font-size:12px}
.relpr .acts{justify-content:flex-end}
.rel button.small{padding:5px 10px;font-size:12px}
.rel details{margin-top:6px}.rel summary{font-size:12.5px}
@media(max-width:900px){
  header{gap:10px;padding:15px 0 10px;margin-bottom:16px}
  .views{order:3;flex-basis:100%;margin:2px 0 0}
  .grid{grid-template-columns:minmax(0,1fr)}
}
@media(max-width:680px){
  .card,.box,.need{padding:14px}
  .stat .l{font-size:12px}.stat .l svg{display:none}
  .stat .n{font-size:22px}
  .stats{margin-bottom:20px}
  .talkrow{margin-left:0}
  .relpr{grid-template-columns:minmax(0,1fr)}
  .relpr .acts{justify-content:flex-start}.relpr .why{text-align:left}
  .dstep{grid-auto-flow:row;grid-template-columns:1fr;gap:0}
  .dg{display:grid;grid-template-columns:60px minmax(0,1fr);gap:8px;padding:8px 0;border-top:1px solid var(--line)}
  .dg .gh{margin:2px 0 0;padding:0;border:0}
  .gn{display:flex;flex-wrap:wrap;gap:6px 14px}
}
@media(max-width:520px){
  .wrap{padding-inline:12px}
  h1{font-size:16px}.logo{width:27px;height:27px}
  .updated{font-size:11px;gap:5px}
  .views{gap:2px}.views a{padding:7px 4px;gap:4px;font-size:12.5px;flex:auto}
  .views .tc{padding:0 4px}
  .stats{grid-template-columns:1fr 1fr;padding:0}
  .stat{padding:10px 12px;gap:3px}
  .stat:nth-child(odd){border-left:0}.stat:nth-child(n+3){border-top:1px solid var(--line)}
  .resolve input{flex-basis:100%}
  .reply-tip{left:0;right:auto}
  .tablist{gap:16px}
}
`;
  document.head.append(style);
  document.body.innerHTML = '\n<div class="wrap">\n  <header>\n    <div class="logo"><svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">\n      <circle cx="12" cy="12" r="3" fill="currentColor" stroke="none" />\n      <ellipse cx="12" cy="12" rx="11" ry="5" transform="rotate(-38 12 12)" />\n      <path d="M5 11a7 7 0 0 1 11-5M19 13a7 7 0 0 1-11 5" /></svg></div>\n    <h1>Mission Control</h1>\n    <nav class="views" aria-label="Main views">\n      <a href="#" data-view="projects">Projects</a>\n      <a href="#" data-view="reviews" id="nav-reviews">Reviews <span id="revcount" class="tc warn"></span></a>\n      <a href="#" data-view="releases" id="nav-releases">Releases</a>\n      <a href="#" data-view="history">History</a>\n    </nav>\n    <span id="mode" class="pill p-mute" style="display:none"></span>\n    <div class="updated"><span class="dot" id="dot"></span>\n      <span id="updated"><span class="spin" aria-hidden="true"></span>loading\u2026</span></div>\n  </header>\n  <section id="startup" hidden></section>\n  <div class="err" id="dry">Preview \xB7 You can browse projects and reviews.\n    Replies, approvals and deployments are disabled.</div>\n  <div class="err" id="err"></div>\n  <div class="err" id="cap"></div>\n  <div class="stats" id="stats"></div>\n  <section><h2>Needs you</h2><div id="needs" class="needs"></div></section>\n  <nav id="tabs" class="tabs" aria-label="Projects">\n    <div class="switcher"><div class="tablist"></div><select aria-label="Select project"></select></div>\n    <div class="project-ref"></div>\n  </nav>\n  <div id="projects"></div>\n  <section id="history" style="display:none"><h2>Finished work</h2><div id="histlist"></div></section>\n  <section id="reviews" style="display:none">\n    <div class="review-heading">\n      <h2>Team reviews</h2>\n      <button id="check-reviews" type="button" disabled aria-describedby="check-status">Check for updates</button>\n      <span class="muted" id="check-status" role="status"></span>\n    </div>\n    <div id="revlist"></div>\n  </section>\n  <section id="releases" style="display:none">\n    <div class="relhead"><h2 style="margin:0">Production releases</h2><button class="jump">Rollback \u2193</button></div>\n    <div id="rellist"></div>\n    <h2 id="rollback-title" style="margin-top:22px">Rollback</h2>\n    <div id="rollback"></div>\n  </section>\n  <section id="actions-sec"><h2>Actions</h2>\n    <div class="m" style="margin-bottom:6px">Every write Mission Control made outside this machine, newest first,\n      with how to undo it.</div>\n    <div id="actions"></div>\n  </section>\n  <section><h2>Services and ports</h2><div id="services"></div></section>\n</div>\n';
  return start({ ...platform, shotAttribute: "data-shot" });
}
export {
  mount
};
