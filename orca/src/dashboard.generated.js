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
      else error = response.headers.get("content-type")?.includes("text/html") ? "Check failed. Refresh and retry." : await response.text();
    } catch {
      error = "Could not confirm the request. Check the connection.";
    } finally {
      sending = false;
      render(snapshot);
    }
  });
  return render;
}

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
function outputLink(cap, link2, raw, lexer2) {
  const href = link2.href;
  const title = link2.title ? escape$1(link2.title) : null;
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
        const link2 = /^([^'"]*[^\s])\s+(['"])(.*)\2/.exec(href);
        if (link2) {
          href = link2[1];
          title = link2[3];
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
      const link2 = links[linkString.toLowerCase()];
      if (!link2) {
        const text = cap[0].charAt(0);
        return {
          type: "text",
          raw: text,
          text
        };
      }
      return outputLink(cap, link2, cap[0], this.lexer);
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

// ../bin/ui/dashboard.js
var linkTarget = (value) => allowedUrl(value) ? esc(value) : "#";
function start({ fetch, confirm, alert, localStorage, location, interval, shotAttribute }) {
  let PHASES = ["DESIGN", "PLAN_REVIEW", "SIGNOFF", "BUILDING", "OWNER_TRY", "AUDIT", "REVIEW", "MANUAL_TEST", "PUSHED", "SHEPHERD", "APPROVAL", "QUEUE", "SHIP_CHECK", "DONE"];
  let ALIAS = { HUMAN_TEST: "OWNER_TRY", BRAINSTORM: "DESIGN", PLAN: "DESIGN", CI: "SHEPHERD", LABELLED: "APPROVAL", MERGED: "SHIP_CHECK", RELEASED: "SHIP_CHECK", VERIFIED: "SHIP_CHECK" };
  let REPOS = {}, DEFAULT_REPO = null;
  const ghBase = (repo) => `https://github.com/${(REPOS[repo || DEFAULT_REPO] || {}).github || ""}`;
  const prUrl = (n, repo) => `${ghBase(repo)}/pull/${n}`;
  function trackers() {
    const seen = /* @__PURE__ */ new Set();
    return Object.values(REPOS).map((r) => r.tracker || {}).filter((t) => t.key_pattern && t.issue_url && !t.key_pattern.startsWith("#")).filter((t) => !seen.has(t.key_pattern) && seen.add(t.key_pattern));
  }
  function issueUrl(key, repo) {
    const options2 = repo && REPOS[repo]?.tracker?.key_pattern ? [REPOS[repo].tracker] : trackers();
    const t = options2.find((t2) => new RegExp("^(?:" + t2.key_pattern + ")$").test(key));
    return t?.issue_url ? t.issue_url.replace("{key}", encodeURIComponent(key.replace(/^#/, ""))) : null;
  }
  function issueLink(key, cls = "lnk lin-l", repo) {
    const url = issueUrl(key, repo);
    return allowedUrl(url) ? `<a class="${cls}" href="${esc(url)}" target="_blank">${esc(key)}</a>` : esc(key);
  }
  function urlLabel(url) {
    const u = url.replace(/&amp;/g, "&");
    if (u.startsWith(location.origin + "/open?")) return "Open in Orca \u2197";
    const m = u.match(/github\.com\/([\w.-]+\/[\w.-]+)\/pull\/(\d+)/);
    if (m) return `${m[1] === (REPOS[DEFAULT_REPO] || {}).github ? "" : m[1].split("/")[1] + " "}PR #${m[2]} \u2197`;
    return u.replace(/^https?:\/\//, "").slice(0, 40) + " \u2197";
  }
  function linkifyText(html2) {
    let out = html2.replace(/(^|[\s(,])#(\d{1,6})\b/g, (m, pre, n) => `${pre}<a class="lnk pr-l" href="${prUrl(n)}" target="_blank">#${n}</a>`);
    for (const t of trackers())
      out = out.replace(new RegExp("(?<![\\w/-])(?:" + t.key_pattern + ")(?![\\w-])", "g"), (k) => issueLink(k));
    return out;
  }
  function linkify(html2) {
    return html2.split(/(https?:\/\/[^\s<]+[^\s<.,;)])/).map((part, i) => i % 2 ? `<a class="lnk" href="${part}" target="_blank">${urlLabel(part)}</a>` : linkifyText(part)).join("");
  }
  function orcaLink(path) {
    return path ? `<a class="pill p-accent" href="/open?path=${encodeURIComponent(path)}" target="_blank" title="Switch Orca to this workspace">Open in Orca \u2197</a>` : "";
  }
  function agentLink(w) {
    return w.tab ? `<a class="pill p-ok" href="/agent?terminal=${encodeURIComponent(w.tab)}" target="_blank" title="Switch Orca to this agent's tab">Watch \u2197</a>` : "";
  }
  function prLinks(text, repo) {
    const nums = [...String(text || "").matchAll(/#(\d{1,6})\b/g)].map((m) => m[1]);
    return nums.map((n) => `<a class="pill p-info" href="${prUrl(n, repo)}" target="_blank">PR #${n} \u2197</a>`).join("");
  }
  let SIDES = ["SIGNOFF_OWNER", "BLOCKED_OWNER", "BLOCKED_APPROVAL", "FAILED", "QUEUED", "PAUSED", "READY"];
  let SIDE_ALIAS = {};
  let DRIVERS = { SIGNOFF: "OWNER", OWNER_TRY: "OWNER" };
  function phaseOf(text) {
    const t = String(text || "").toUpperCase();
    const found = [...SIDES, ...Object.keys(SIDE_ALIAS)].find((s) => new RegExp("(^|[^A-Z0-9_])" + s + "([^A-Z0-9_]|$)").test(t));
    const side = SIDE_ALIAS[found] || found;
    let best = -1, bestPos = Infinity;
    for (const name of [...PHASES, ...Object.keys(ALIAS)]) {
      const m = t.match(new RegExp("\\b" + name + "\\b"));
      if (m && m.index < bestPos) {
        bestPos = m.index;
        best = PHASES.indexOf(ALIAS[name] || name);
      }
    }
    return { index: best, side };
  }
  const STAGES = [
    ["Design", ["DESIGN", "PLAN_REVIEW", "SIGNOFF"]],
    ["Build", ["BUILDING", "OWNER_TRY"]],
    ["Check", ["AUDIT", "REVIEW", "MANUAL_TEST"]],
    ["Ship", ["PUSHED", "SHEPHERD", "APPROVAL", "QUEUE"]],
    ["Live", ["SHIP_CHECK", "DONE"]]
  ];
  const STEP_LABEL = {
    DESIGN: "design",
    PLAN_REVIEW: "plan review",
    SIGNOFF: "your sign-off",
    BUILDING: "build",
    OWNER_TRY: "you try it",
    AUDIT: "audit",
    REVIEW: "review",
    MANUAL_TEST: "manual test",
    PUSHED: "push",
    SHEPHERD: "CI",
    APPROVAL: "approval",
    QUEUE: "queue",
    SHIP_CHECK: "release",
    DONE: "done"
  };
  const stepLabel = (id) => STEP_LABEL[id] || id.replace(/_/g, " ").toLowerCase();
  function stageIndex(name) {
    const at = PHASES.indexOf(name);
    for (let i = at; i >= 0; i--) {
      const s = STAGES.findIndex(([, ids]) => ids.includes(PHASES[i]));
      if (s >= 0) return s;
    }
    return at >= 0 ? 0 : -1;
  }
  function stages() {
    return STAGES.map(([label], s) => [label, PHASES.filter((n) => stageIndex(n) === s).map((id) => [id, stepLabel(id)])]).filter(([, steps]) => steps.length);
  }
  function currentStep(phase) {
    if (phase.side === "SIGNOFF_OWNER" && PHASES.includes("SIGNOFF")) return "SIGNOFF";
    if (phase.side === "BLOCKED_APPROVAL") return "APPROVAL";
    return phase.index >= 0 ? PHASES[phase.index] : null;
  }
  function pipeline(phase, item) {
    const gates = item._gates || {}, known = new Set(PHASES);
    const extras = Object.entries(gates).filter(([id, g]) => !known.has(id) && g.after);
    const groups0 = stages().map(([label, steps]) => [label, steps.flatMap((st) => [
      st,
      ...extras.filter(([, g]) => g.after === st[0]).map(([id, g]) => [id, g.label || stepLabel(id)])
    ])]);
    const flat = groups0.flatMap(([, steps]) => steps.map(([id]) => id));
    const extraNow = extras.map(([id]) => id).find((id) => new RegExp("\\b" + id + "\\b").test(String(item.Phase || "").toUpperCase()));
    const cur = flat.indexOf(extraNow || currentStep(phase));
    const blocked = !!(phase.side && phase.side !== "QUEUED" && phase.side !== "PAUSED");
    let n = 0;
    const groups = groups0.map(([label, steps]) => {
      const nodes = steps.map(([id, sub]) => {
        const k = n++;
        let state = cur < 0 ? "todo" : k < cur ? "done" : k === cur ? blocked ? "blocked" : "now" : "todo";
        const g = gates[id];
        if (g && g.last === "FAIL" && k !== cur) state = "failed";
        if (g && g.last === "SKIP" && k !== cur) state = "skipped";
        const unseen = DRIVERS[id] === "OWNER" && state === "done" && !(g && (g.last === "PASS" || g.last === "SKIP"));
        if (unseen) state = "missed";
        const mark = state === "done" ? "\u2713" : state === "blocked" ? "!" : state === "failed" ? "\u2715" : "";
        const tip = !g ? "" : g.last === "SKIP" ? ` title="${esc(`${sub}: skipped${g.reason ? " \u2014 " + g.reason : ""}`)}"` : ` title="${esc(`${sub}: ${g.fails} failed round${g.fails === 1 ? "" : "s"}; last ${g.last}${g.round ? " (r" + g.round + ")" : ""}${g.time ? " at " + g.time : ""}`)}"`;
        const tip2 = unseen ? ` title="${esc(sub + ": never happened (no gate line)")}"` : tip;
        return `<div class="dn ${state}"${tip2}><div class="node">${mark}</div><div class="lab">${esc(sub)}</div></div>`;
      }).join("");
      const first = n - steps.length, last = n - 1;
      const gstate = cur < 0 ? "todo" : last < cur ? "done" : first <= cur ? "now" : "todo";
      return `<div class="dg ${gstate}"><div class="gh">${label}</div><div class="gn">${nodes}</div></div>`;
    }).join("");
    const detail = String(item.Phase || "").replace(/_/g, " ").toLowerCase();
    const caption = phase.side === "QUEUED" || detail === PHASES[phase.index]?.replace(/_/g, " ").toLowerCase() ? "" : detail;
    return `<div class="dstep">${groups}</div>${caption ? `<div class="now-cap">${esc(caption.slice(0, 90))}</div>` : ""}`;
  }
  function phasePill(text, phase) {
    if (phase.side === "QUEUED") return '<span class="pill p-mute">queued</span>';
    if (phase.side === "PAUSED") return '<span class="pill p-mute">paused</span>';
    if (phase.side) return `<span class="pill p-warn">${esc(phase.side.replace("_", " ").toLowerCase())}</span>`;
    if (phase.index >= 0) return `<span class="pill sp">${esc(PHASES[phase.index].replace("_", " ").toLowerCase())}</span>`;
    return `<span class="pill p-mute">${esc(String(text).slice(0, 30) || "\u2014")}</span>`;
  }
  function prPills(pr) {
    const out = [];
    out.push(pr.state === "MERGED" ? '<span class="pill p-ok">merged</span>' : pr.state === "CLOSED" ? '<span class="pill p-bad">closed</span>' : '<span class="pill p-info">open</span>');
    if (pr.isInMergeQueue) out.push(`<span class="pill p-accent">merge queue \xB7 ${esc((pr.queue || "").toLowerCase())}</span>`);
    const rd = pr.reviewDecision;
    if (rd) out.push(`<span class="pill ${rd === "APPROVED" ? "p-ok" : rd === "CHANGES_REQUESTED" ? "p-warn" : "p-mute"}">review: ${esc(rd.replace("_", " ").toLowerCase())}</span>`);
    const ck = pr.checks;
    if (ck) out.push(`<span class="pill ${ck === "SUCCESS" ? "p-ok" : ck === "FAILURE" || ck === "ERROR" ? "p-bad" : "p-info"}">checks: ${esc(ck.toLowerCase())}</span>`);
    return out.join("");
  }
  function issuePill(state) {
    const cls = { IN_REVIEW: "p-info", IN_PROGRESS: "p-accent", DONE: "p-ok" }[state] || "p-mute";
    return `<span class="pill ${cls}">${esc(String(state).replace(/_/g, " ").toLowerCase())}</span>`;
  }
  document.addEventListener("input", (e) => {
    if (e.target.matches(".resolve input")) {
      const box = e.target.closest(".resolve");
      delete box.dataset.changed;
      replyErrors.delete(box.dataset.ids);
      replyState(box);
    }
  });
  document.addEventListener("toggle", (e) => {
    if (e.target.matches("details.shotbox")) shotToggle(e.target);
  }, true);
  document.addEventListener("click", (e) => {
    const shot = e.target.closest(".shots a[data-cap]");
    if (shot) {
      e.preventDefault();
      openShot(shot);
      return;
    }
    const b = e.target.closest("button");
    if (!b || b.disabled) return;
    if (b.matches(".review-more")) {
      b.setAttribute("aria-expanded", String(b.getAttribute("aria-expanded") !== "true"));
      fitReviewShots(b);
      return;
    }
    if (b.matches("[data-cleanup]")) return freePorts();
    if (b.matches(".relhead .jump")) document.getElementById("rollback-title").scrollIntoView();
    if (b.matches(".resolve .respond")) answerNeed(b.closest(".resolve"), "respond");
    if (b.matches(".resolve .close")) answerNeed(b.closest(".resolve"), "resolve");
    if (b.matches(".approve button")) approvePr(b.closest(".approve").querySelector("textarea").dataset.n, b);
    const app = b.closest(".rel[data-app]")?.dataset.app;
    if (!app) return;
    if (b.hasAttribute("data-latest")) releaseLatest(app);
    if (b.hasAttribute("data-upto")) releaseUpTo(app, Number(b.dataset.upto));
    if (b.hasAttribute("data-rollback")) rollBack(app, Number(b.dataset.rollback));
  });
  const SHOTS_CLOSED = new Set(JSON.parse(localStorage.getItem("shotsClosed") || "[]"));
  function shotToggle(d) {
    d.open ? SHOTS_CLOSED.delete(d.dataset.sk) : SHOTS_CLOSED.add(d.dataset.sk);
    localStorage.setItem("shotsClosed", JSON.stringify([...SHOTS_CLOSED]));
  }
  let shotList = [], shotAt = 0;
  function showShot() {
    const a = shotList[shotAt], box = document.getElementById("lightbox");
    box.innerHTML = `<button class="lbnav prev" aria-label="Previous">\u2039</button><div class="lbimage"><img alt="${esc(a.dataset.cap)}"></div><button class="lbnav next" aria-label="Next">\u203A</button>
      <div class="lbtools"><button class="lbzoom">Zoom in</button><span>${esc(a.dataset.cap)} \xB7 ${shotAt + 1} / ${shotList.length}</span><button>Close</button></div>`;
    const source = a.querySelector("img"), target = box.querySelector("img");
    if (source.dataset.shot && !source.src) source.addEventListener("load", () => {
      target.src = source.src;
    }, { once: true });
    else target.src = source.src || a.href;
    const zoom = box.querySelector(".lbzoom");
    zoom.onclick = (e) => {
      e.stopPropagation();
      zoom.textContent = box.querySelector(".lbimage").classList.toggle("zoom") ? "Fit" : "Zoom in";
    };
    box.querySelector("img").onclick = (e) => {
      e.stopPropagation();
      zoom.click();
    };
    box.querySelector(".prev").onclick = (e) => {
      e.stopPropagation();
      stepShot(-1);
    };
    box.querySelector(".next").onclick = (e) => {
      e.stopPropagation();
      stepShot(1);
    };
  }
  function stepShot(n) {
    shotAt = (shotAt + n + shotList.length) % shotList.length;
    showShot();
  }
  function openShot(a) {
    let box = document.getElementById("lightbox");
    if (!box) {
      box = document.createElement("div");
      box.id = "lightbox";
      box.onclick = () => box.classList.remove("on");
      document.addEventListener("keydown", (e) => {
        if (!box.classList.contains("on")) return;
        if (e.key === "Escape") box.classList.remove("on");
        else if (e.key === "ArrowRight" || e.key === "ArrowDown") {
          e.preventDefault();
          stepShot(1);
        } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
          e.preventDefault();
          stepShot(-1);
        }
      });
      document.body.appendChild(box);
    }
    shotList = [...a.closest(".shots").querySelectorAll("a")];
    shotAt = shotList.indexOf(a);
    showShot();
    box.classList.add("on");
    return false;
  }
  function humanTestLinks(p, it) {
    const h = it._human;
    if (!h) return "";
    const down = h.url && h.up === false ? `<span class="pill p-warn">${esc(h.url.replace(/^https?:\/\//, ""))} is not running \u2014 the brain is restarting it</span>` : "";
    const test = h.url && h.up !== false ? `<a class="testbtn" href="/testtab?p=${encodeURIComponent(p.id)}&item=${encodeURIComponent(it.Item)}" target="_blank">\u25B6 Test here: ${esc(h.url.replace(/^https?:\/\//, ""))} \u2197</a>` : "";
    const steps = /^review-\d+$/.test(it.Item) ? "" : `<a class="pill sp s-check" href="/plan?f=${encodeURIComponent(p.id + "/plans/" + h.file)}" target="_blank">${/^review-/.test(it.Item) ? "Review guide and my take" : "Test steps"} \u2197</a>`;
    const sims = (h.simulators || []).map((dev) => `<a class="pill sp s-build" href="/sim?p=${encodeURIComponent(p.id)}&item=${encodeURIComponent(it.Item)}&device=${encodeURIComponent(dev)}" target="_blank">\u{1F4F1} ${esc(dev)} \u2197</a>`).join("");
    return `<div class="testrow">${test}${down}${sims}${steps}</div>`;
  }
  function talkLinks(d, project, item) {
    const found = (project?.workers || []).filter((w) => item && w.item === item.Item && w.tab && w.live === "live").slice(0, 3);
    if (!found.length && d.dispatcher) return `<a class="pill talk" href="/agent?terminal=${encodeURIComponent(d.dispatcher)}" target="_blank">Talk to dispatcher \u2197</a>`;
    return found.map((w) => `<a class="pill talk" href="/agent?terminal=${encodeURIComponent(w.tab)}" target="_blank">Talk to ${esc(String(w.title).replace(/^[\w-]+:\s*/, ""))}${w.idle ? " (idle)" : ""} \u2197</a>`).join(" ");
  }
  const answered = /* @__PURE__ */ new Set();
  function resolveBox(d, e) {
    const agent = e.agent;
    const tip = "reply-tip-" + encodeURIComponent(JSON.stringify(e.ids));
    return `<div class="resolve" data-ids="${esc(JSON.stringify(e.ids))}" data-revision="${esc(e.revision)}" data-project="${esc(e.project || "")}" data-line="${esc((e.item ? e.item + ": " : "") + e.text)}" data-agent="${esc(agent || "")}">
      <input type="text" maxlength="1500" aria-label="Reply" aria-describedby="${tip}" enterkeyhint="send" placeholder="Reply to ${agent ? "agent and dispatcher" : "dispatcher"}">
      <span class="reply-action">
        <button class="respond" aria-describedby="${tip}" disabled>Respond</button>
        <span class="reply-tip" id="${tip}" role="tooltip">Respond or press Enter to send your reply and clear ${e.ids.length > 1 ? "all " + e.ids.length + " requests" : "this request"}. The agent will ask again if needed.</span>
      </span>
      <button class="close">Mark resolved</button>
      <span class="rstate" role="status"></span></div>`;
  }
  const SPIN = '<span class="spin" aria-hidden="true"></span>';
  const waiting = (el, text) => {
    el.innerHTML = SPIN + esc(text);
  };
  const sending = /* @__PURE__ */ new Set(), replyErrors = /* @__PURE__ */ new Map();
  function replyState(box) {
    const field = box.querySelector("input"), busy = sending.has(box.dataset.ids);
    field.disabled = busy || !!(window.lastData.dry || window.lastData.syncing);
    const changed = !!box.dataset.changed;
    box.querySelector(".respond").disabled = field.disabled || changed || !field.value.trim();
    const status = box.querySelector(".rstate"), error = replyErrors.get(box.dataset.ids);
    status.classList.toggle("bad", !!error);
    status.textContent = changed ? "Request or recipient changed. Check and edit your reply before sending." : error || "";
    const close = box.querySelector(".close");
    close.disabled = field.disabled || changed;
    close.textContent = field.value.trim() ? "Send & resolve" : "Mark resolved";
    if (busy) waiting(status, "Sending\u2026");
  }
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.isComposing || e.keyCode === 229 || !e.target.matches?.(".resolve input")) return;
    e.preventDefault();
    e.stopPropagation();
    if (!e.repeat) answerNeed(e.target.closest(".resolve"), "respond");
  }, true);
  async function answerNeed(box, action) {
    const { ids: key, project, line, agent, changed } = box.dataset;
    const field = box.querySelector("input"), note = field.value;
    if (changed || field.disabled || sending.has(key) || action === "respond" && !note.trim()) return;
    const ids = JSON.parse(key);
    sending.add(key);
    replyErrors.delete(key);
    replyState(box);
    const findBox = () => [...document.querySelectorAll(".resolve")].find((el) => el.dataset.ids === key);
    try {
      const r = await fetch("/" + action, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Mission-Control": action },
        body: JSON.stringify({ ids, project, line, agent, note, revision: box.dataset.revision })
      });
      if (!r.ok) {
        replyErrors.set(key, "Could not confirm delivery. Check before retrying.");
        return;
      }
      drafts.delete(fieldKey(field));
      const current = findBox();
      if (current) current.querySelector("input").value = "";
      answered.add(key);
      keepTyping(() => renderView(window.lastData));
    } catch {
      replyErrors.set(key, "Delivery unconfirmed. Check before retrying.");
    } finally {
      sending.delete(key);
      const current = findBox();
      if (current) replyState(current);
    }
  }
  function renderServices(d) {
    const el = document.getElementById("services");
    const servers = d.services || [], docker = d.docker || [];
    const stale = servers.filter((x) => x.state === "STALE").length;
    const portLinks = (ports) => ports.map((n) => `<a class="port" href="http://localhost:${n}" target="_blank">:${n}</a>`).join(" ");
    const rows = servers.map((x) => `<tr class="${x.state === "STALE" ? "stale" : ""}">
        <td><span class="pill ${x.state === "STALE" ? "p-warn" : "p-ok"}" title="${esc(x.why)}">${x.state === "STALE" ? "stale" : "in use"}</span></td>
        <td>${portLinks(x.ports)}</td><td>${esc(x.kind || "")}</td>
        <td>${x.item ? `<b>${esc(x.item)}</b> <span class="muted">${esc(x.project)}</span>` : `<span class="muted mono">${esc(x.folder.slice(-60))}</span>`}</td>
        <td class="muted">${x.age_h} h</td><td class="muted">pid ${x.pid}</td></tr>`).join("");
    const drows = docker.map((x) => `<tr><td><span class="pill p-mute">docker</span></td><td>${portLinks(x.ports)}</td>
        <td>${esc(x.name)}${x.count > 1 ? ` <span class="muted">\xD7${x.count}</span>` : ""}</td>
        <td class="muted mono">${esc((x.folder || "").slice(-60))}</td>
        <td class="muted">${esc(x.age || "")}</td><td></td></tr>`).join("");
    el.innerHTML = `<div class="card svc">
      <div class="svchead"><span>${servers.length} dev server${servers.length === 1 ? "" : "s"} \xB7 ${docker.reduce((a, x) => a + x.count, 0)} Docker containers</span>
      ${stale ? `<button class="relbtn" data-cleanup><span class="dot"></span>Free ${stale} stale port${stale === 1 ? "" : "s"}</button>` : '<span class="pill p-ok">no stale dev servers</span>'}</div>
      <table>${rows || '<tr><td colspan=6 class="muted">No local dev server is running.</td></tr>'}${drows}</table></div>`;
  }
  function currentView(d) {
    const v = localStorage.getItem("view");
    const shown = ["history", ...d.areas && d.areas.team_reviews === "on" ? ["reviews"] : [], ...d.areas && d.areas.releases === "on" ? ["releases"] : []];
    return shown.includes(v) ? v : "projects";
  }
  function renderMode(d) {
    REPOS = d.repos || {};
    DEFAULT_REPO = Object.keys(REPOS)[0] || null;
    document.getElementById("nav-reviews").style.display = d.areas && d.areas.team_reviews === "on" ? "" : "none";
    document.getElementById("nav-releases").style.display = d.areas && d.areas.releases === "on" ? "" : "none";
    document.getElementById("dry").style.display = d.dry ? "block" : "none";
    const mode = document.getElementById("mode"), on = Object.entries(d.writes || {}).filter(([, v]) => v === "on").map(([k]) => k);
    mode.style.display = "";
    mode.textContent = d.dry ? "Preview" : d.read_only ? "READ-ONLY" : "Autonomous \xB7 " + on.join(", ");
    mode.className = "pill " + (d.dry || d.read_only ? "p-warn" : "p-info");
    mode.title = "Write kinds in config.toml [writes]: " + Object.entries(d.writes || {}).map(([k, v]) => `${k} ${v}`).join(", ");
  }
  function renderActions(rows) {
    const el = document.getElementById("actions");
    el.innerHTML = rows.length ? `<div class="card"><table>${rows.map((r) => `<tr>
        <td class="muted mono">${esc(String(r.at || "").replace("T", " ").slice(0, 16))}</td>
        <td><span class="pill p-mute">${esc(r.kind)}</span></td>
        <td class="mono">${esc((r.argv || []).join(" ").slice(0, 120))}</td>
        <td>${esc(r.item || "")}</td>
        <td class="muted">${r.exit_code ? `<span class="pill p-bad">exit ${esc(r.exit_code)}</span> ` : ""}${esc(r.undo || "")}</td></tr>`).join("")}</table></div>` : '<div class="card muted">No outside write yet.</div>';
  }
  function costPill(c) {
    if (!c) return "";
    const k = c.tokens >= 1e6 ? (c.tokens / 1e6).toFixed(1) + "M" : Math.round(c.tokens / 1e3) + "k";
    return `<span class="pill p-mute" title="tokens and agent minutes used by this item so far${c.over ? " \u2014 over the step budget" : ""}">${c.over ? "\u26A0 " : ""}${k} tokens \xB7 ${Math.round(c.minutes)} min</span>`;
  }
  function renderView(d) {
    renderMode(d);
    const startup = document.getElementById("startup");
    startup.hidden = !d.local_only;
    if (d.local_only) {
      startup.innerHTML = '<h2>Local projects</h2><p class="muted">Checking agents, pull requests and releases\u2026</p>' + d.projects.map((p) => `<div class="card"><h3>${esc(p.name)}</h3>${p.items.map((i) => `<div>${esc(i.Item)} <span class="pill p-mute">${esc(i.Phase)}</span></div>`).join("")}</div>`).join("");
      return;
    }
    renderActions(d.actions || []);
    const view = currentView(d);
    document.querySelectorAll(".views a").forEach((a) => {
      a.classList.toggle("on", a.dataset.view === view);
      if (a.dataset.view === view) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    const rev = d.projects.find((p) => p.id === "REVIEWS");
    const isRev = (e) => e.project === "REVIEWS" || !e.project && /\breview-\d+|\bREVIEWS\b|Review ready/i.test(e.text);
    const ready = rev ? rev.items.filter((it) => /READY/.test(it.Phase || "")).length : 0;
    document.getElementById("revcount").textContent = ready || "";
    const needs = (d.needs || []).filter((e) => !answered.has(JSON.stringify(e.ids)));
    const part = view === "reviews" ? { ...d, projects: rev ? [rev] : [], needs: needs.filter(isRev) } : view === "releases" ? { ...d, projects: [], needs: needs.filter((e) => /^deploy/.test(e.kind) || /\brelease/i.test(e.text || "")), elsewhere: needs.length } : view === "history" ? { ...d, projects: [], needs: [] } : { ...d, projects: d.projects.filter((p) => p.id !== "REVIEWS" && p.show_tab !== false), needs: needs.filter((e) => !isRev(e)) };
    render(part, d);
    document.getElementById("tabs").style.display = view === "projects" ? "" : "none";
    document.getElementById("projects").style.display = view === "projects" ? "" : "none";
    document.getElementById("reviews").style.display = view === "reviews" ? "" : "none";
    document.getElementById("releases").style.display = view === "releases" ? "" : "none";
    document.getElementById("history").style.display = view === "history" ? "" : "none";
    document.getElementById("stats").style.display = ["releases", "history"].includes(view) ? "none" : "";
    document.getElementById("actions-sec").style.display = view === "projects" ? "" : "none";
    if (view === "reviews") {
      renderReviewCheck(d);
      renderReviews(rev);
    }
    if (view === "releases") renderReleases(d.releases || []);
    if (view === "history") renderHistory(d.history || []);
    if (d.writes?.approval === "off") {
      document.querySelectorAll(".approve button").forEach((button) => {
        button.disabled = true;
        button.textContent = "PR approvals disabled";
        button.title = "The approval switch is off in [writes].";
      });
    }
    if (d.dry || d.syncing) {
      document.querySelectorAll(".approve textarea,.approve button,[data-cleanup],[data-latest],[data-upto],[data-rollback]").forEach((control) => {
        control.disabled = true;
      });
    }
  }
  function renderHistory(list2) {
    document.getElementById("histlist").innerHTML = list2.map((p) => `<div class="card rel">
        <div class="relhead"><h3>${esc(p.name)}</h3><span class="pill ${p.active ? "p-info" : "p-mute"}">${p.active ? "active" : "closed"}</span>
          ${p.tracker_url ? `<a class="pill p-mute" href="${linkTarget(p.tracker_url)}" target="_blank">Tracker \u2197</a>` : ""}</div>
        ${p.items.map((r) => `<div class="relpr"><div><div class="t">${esc(readableTitle(r.item.replace(/[-_]+/g, " ")))} ${r.prs.map((n) => prNum(n, p.repo)).join(" ")}</div>
          <div class="m">${r.issues.map((id) => issueLink(id, "", p.repo)).join(", ")}${r.pending ? ' <span class="pill p-warn">Released \xB7 verification pending</span>' : r.done ? " \xB7 finished " + esc(r.done) : ""}</div></div></div>`).join("")}
      </div>`).join("") || '<div class="card muted">Nothing finished yet.</div>';
  }
  function ago(iso) {
    const s = (Date.now() - new Date(iso)) / 1e3;
    const rel = s < 3600 ? `${Math.max(1, Math.round(s / 60))} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} d ago`;
    return `<span title="${esc(new Date(iso).toLocaleString())}">${rel}</span>`;
  }
  const shaLink = (sha, repo) => `<a class="sha" href="${ghBase(repo)}/commit/${esc(sha)}" target="_blank">${esc(sha.slice(0, 10))}</a>`;
  const prNum = (n, repo) => n ? `<a class="lnk pr-l" href="${prUrl(n, repo)}" target="_blank">#${n}</a>` : "";
  const aid = (a) => `${a.repo}/${a.key}`;
  function shipWarnings(app, prs) {
    const out = [];
    const migrations = prs.flatMap((p) => p.migrations || []);
    if (migrations.length) out.push(`DB migration added: ${migrations.map((m) => m.split("/").slice(-3).join("/")).join(", ")}`);
    const schema = prs.filter((p) => p.schema);
    if (schema.length) out.push(`API schema changes in ${schema.map((p) => "#" + (p.number || p.sha.slice(0, 10))).join(", ")}: release the other apps after this`);
    const first = [...new Set(prs.flatMap((p) => p.deploy_first || []))];
    const firstApp = (window.lastData.releases || []).find((x) => x.repo === app.repo && x.deploy_first);
    if (first.length) out.push(`Release ${firstApp ? firstApp.name : "the deploy-first app"} first: this build needs the API schema change of ${first.map((n) => "#" + n).join(", ")}, which is not live yet`);
    return out;
  }
  function renderReleases(apps) {
    const el = document.getElementById("rellist");
    el.innerHTML = apps.map((a) => {
      if (a.error) return `<div class="card rel"><div class="relhead"><h3>${esc(a.name)}</h3><span class="pid">${esc(a.environment)}</span></div><div class="warn">Cannot read: ${esc(a.error)}</div></div>`;
      const prs = a.prs || [];
      const latestShips = prs.filter((p) => (a.latest_ships || []).includes(p.sha));
      const seenRuns = /* @__PURE__ */ new Set();
      const latestRow = a.latest ? prs.findIndex((p) => p.run?.run_id === a.latest.run_id) : -1;
      const latestButton = `<button class="go" data-latest="1">Release latest</button>`;
      function releaseControl(p, i) {
        if (i === latestRow) return latestButton;
        const run = p.run?.run_id;
        if (!run || run === a.latest?.run_id || seenRuns.has(run))
          return `<span class="why">${esc(p.no_run || "")}</span>`;
        seenRuns.add(run);
        return `<button class="go small" data-upto="${i}">Release up to here</button>`;
      }
      const rows = prs.map((p, i) => `<div class="relpr" data-i="${i}">
          <div><div class="t">${esc(readableTitle(p.title))} ${prNum(p.number, a.repo)}</div>
            <div class="m">${esc(p.author)} \xB7 merged ${ago(p.merged)} \xB7 ${shaLink(p.sha, a.repo)}</div>
            ${((w) => w.length ? `<div class="warns">${w.map((x) => `<div class="warn">\u26A0 ${esc(x)}</div>`).join("")}</div>` : "")(shipWarnings(a, [p]))}</div>
          <div class="acts">${releaseControl(p, i)}</div></div>`).join("");
      return `<div class="card rel" data-app="${esc(aid(a))}">
        <div class="relhead"><h3>${esc(a.name)}</h3><span class="pid">${esc(a.environment)}</span>
          <span class="pill ${prs.length ? "p-warn" : "p-ok"}">${prs.length ? prs.length + " unreleased PR" + (prs.length === 1 ? "" : "s") : "up to date"}</span></div>
        <div class="live"><b>Live now</b> ${shaLink(a.live.sha, a.repo)} \xB7 ${ago(a.live.at)} \xB7 ${prNum(a.live.number, a.repo)} ${esc(readableTitle(a.live.title))}
          ${a.live.url ? `<a class="pill p-mute" href="${linkTarget(a.live.url)}" target="_blank">run \u2197</a>` : ""}</div>
        ${(a.deploying || []).map((x) => `<div class="live"><span class="pill p-info">deploying now</span> ${shaLink(x.sha, a.repo)} <a class="pill p-mute" href="${linkTarget(x.url)}" target="_blank">run \u2197</a></div>`).join("")}
        <div class="latest">${a.latest ? `${latestRow < 0 ? latestButton : ""}
             <span class="m">ships ${latestShips.length} PR${latestShips.length === 1 ? "" : "s"} \xB7 ${shaLink(a.latest.sha, a.repo)}</span>
             <a class="pill p-mute" href="${linkTarget(a.latest.url)}" target="_blank">waiting run \u2197</a>` : `<span class="m">${prs.length ? "No deploy run waits for approval yet." : "Nothing to release."}</span>`}${relState("release", aid(a))}</div>
        ${rows}</div>`;
    }).join("") || '<div class="card muted"><span class="spin" aria-hidden="true"></span>Loading the deploys from GitHub\u2026</div>';
    document.getElementById("rollback").innerHTML = apps.filter((a) => !a.error).map((a) => `<div class="card rel" data-app="${esc(aid(a))}">
        <div class="relhead"><h3>${esc(a.name)}</h3><span class="m">"Rollback" removes that deploy and every newer one: it re-runs the production deploy just before it, which then waits for your approval like any production deploy. Other environments are not touched.</span></div>
        ${(a.history || []).map((h) => `<div class="relpr">
          <div><div class="t">${shaLink(h.sha, a.repo)} ${prNum(h.number, a.repo)} ${esc(h.title)}</div>
            <div class="m">went live ${ago(h.at)}${h.url ? ` \xB7 <a href="${linkTarget(h.url)}" target="_blank">run \u2197</a>` : ""}</div>
            ${h.removes.length ? `<div class="m">removes ${h.removes.length} PR${h.removes.length === 1 ? "" : "s"}:<br>${h.removes.map((u) => `${prNum(u.number, a.repo)} ${esc(u.title)}`).join("<br>")}</div>` : ""}
            ${h.warnings.length ? `<div class="warns">${h.warnings.map((w) => `<div class="warn">\u26A0 ${esc(w)}</div>`).join("")}</div>` : ""}</div>
          <div class="acts">${h.can_rerun ? `<button class="go small back" data-rollback="${esc(h.run_id)}">Rollback</button>` : '<span class="why">older than 30 days: GitHub cannot re-run it</span>'}</div></div>`).join("") || '<div class="m">No earlier successful production deploy found.</div>'}
        <div class="latest">${relState("rollback", aid(a))}</div></div>`).join("");
  }
  const relApp = (id) => (window.lastData.releases || []).find((a) => aid(a) === id);
  function shipList(prs) {
    return prs.map((p) => `  #${p.number || p.sha.slice(0, 10)} ${p.title} (${p.author})`).join("\n") || "  (no PR under the app paths; the run ships other changes)";
  }
  const relResults = {};
  const relState = (action, key) => {
    const r = relResults[action + ":" + key];
    return `<span class="rstate ${r ? r.tone : ""}">${r && r.tone === "wait" ? SPIN : ""}${esc(r ? r.text : "")}</span>`;
  };
  async function postRelease(action, key, runId, card, question) {
    if (!await confirm(question)) return;
    if (!card.isConnected) return alert("The list changed. Check the release and try again.");
    const show = (text, tone) => {
      relResults[action + ":" + key] = { text, tone };
      const st = card.querySelector(".rstate");
      st.className = "rstate " + tone;
      tone === "wait" ? waiting(st, text) : st.textContent = text;
    };
    card.querySelectorAll("button").forEach((b) => b.disabled = true);
    show(action === "release" ? "approving\u2026" : "starting the re-run\u2026", "wait");
    try {
      const r = await fetch("/" + action, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Mission-Control": action },
        body: JSON.stringify({ app: relApp(key).key, repo: relApp(key).repo, run_id: runId, revision: relApp(key).revision })
      });
      show(await r.text(), r.ok ? "ok" : "bad");
    } catch (e) {
      show("Failed: " + e, "bad");
    }
    keepTyping(() => renderView(window.lastData));
  }
  function releaseQuestion(a, prs) {
    const warns = shipWarnings(a, prs);
    return `Release ${a.name} to production (${a.environment})?

These PRs ship:
${shipList(prs)}` + (warns.length ? `

Warnings:
${warns.map((w) => "  \u26A0 " + w).join("\n")}` : "");
  }
  function releaseLatest(key) {
    const a = relApp(key), card = document.querySelector(`#rellist .rel[data-app="${key}"]`);
    postRelease("release", key, a.latest.run_id, card, releaseQuestion(a, a.prs.filter((p) => a.latest_ships.includes(p.sha))));
  }
  function releaseUpTo(key, i) {
    const a = relApp(key), card = document.querySelector(`#rellist .rel[data-app="${key}"]`);
    postRelease("release", key, a.prs[i].run.run_id, card, releaseQuestion(a, a.prs.slice(i)));
  }
  function rollBack(key, runId) {
    const a = relApp(key), h = a.history.find((x) => x.run_id === runId), card = document.querySelector(`#rollback .rel[data-app="${key}"]`);
    const q = `Roll back ${h.title} on ${a.name}?

This removes:
${h.removes.map((u) => `  #${u.number} ${u.title}`).join("\n") || "  (no PR under the app paths)"}

It re-runs the production deploy of ${h.target_sha.slice(0, 10)}, which then waits for your approval in GitHub like any production deploy.` + (h.warnings.length ? `

Warnings:
${h.warnings.map((w) => "  \u26A0 " + w).join("\n")}` : "");
    postRelease("rollback", key, runId, card, q);
  }
  document.addEventListener("mouseover", (e) => {
    const b = e.target.closest("#rellist button");
    if (!b) return;
    const card = b.closest(".rel"), a = relApp(card.dataset.app);
    card.querySelectorAll(".relpr").forEach((r) => r.classList.toggle(
      "ships",
      b.dataset.latest ? a.latest_ships.includes(a.prs[+r.dataset.i].sha) : +r.dataset.i >= +b.dataset.upto
    ));
  });
  document.addEventListener("mouseout", (e) => {
    const b = e.target.closest("#rellist button");
    if (b) b.closest(".rel").querySelectorAll(".relpr.ships").forEach((r) => r.classList.remove("ships"));
  });
  async function freePorts() {
    const r = await fetch("/freeports", { method: "POST", headers: { "X-Mission-Control": "freeports" } });
    const w = window.open("", "_blank");
    if (w) w.document.body.innerHTML = '<pre style="font:13px ui-monospace,Menlo,monospace;white-space:pre-wrap">' + esc(await r.text()) + "</pre>";
  }
  function fitReviewShots(button) {
    const grid = button.previousElementSibling;
    const tracks = getComputedStyle(grid).gridTemplateColumns;
    if (!tracks || tracks === "none") return;
    const columns = tracks.split(" ").length;
    const expanded = button.getAttribute("aria-expanded") === "true";
    const extra = grid.children.length - columns;
    [...grid.children].forEach((a, i) => {
      a.hidden = !expanded && i >= columns;
    });
    button.hidden = extra <= 0;
    if (extra > 0) button.textContent = expanded ? "Show first row" : "Show " + extra + " more";
  }
  const renderReviewCheck = reviewCheck(fetch);
  const reviewGridObserver = new ResizeObserver((entries) => {
    for (const { target, contentRect } of entries)
      if (contentRect.width && target.isConnected) fitReviewShots(target.nextElementSibling);
  });
  function reviewShots(rev, it) {
    return (it._shots || []).map((f) => {
      const u = "/shot?f=" + encodeURIComponent(rev.id + "/screenshots/" + it.Item + "/" + f);
      const cap = f.split("/").pop().replace(/\.\w+$/, "").replace(/^\d+[-_]/, "").replace(/[-_]/g, " ");
      return `<a href="${u}" data-cap="${esc(cap)}"><img loading="lazy" ${shotAttribute}="${u}" alt="${esc(cap)}"><span>${esc(cap)}</span></a>`;
    }).join("");
  }
  function reviewGuide(r) {
    if (!r.guide) return '<p class="muted">The short summary of the PR comes in a minute.</p>';
    const body = r.guide.replace(/^(Test here|Simulator):.*\n+/gm, "");
    const parts = body.split(/^(?=## )/m), head = parts[0].startsWith("## ") ? "" : parts.shift();
    const rank = (t) => /^## What (the PR )?change/i.test(t) ? 0 : /^## (My take|First look)/i.test(t) ? 1 : 2;
    const ordered = parts.map((t, i) => [rank(t), i, t]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map((x) => x[2]).join("");
    const html2 = renderMarkdown(ordered.replace(/^## My take \(for [^)]*\)/m, "## My take"));
    const box = document.createElement("div");
    box.innerHTML = html2;
    box.querySelectorAll("code").forEach((c) => {
      const m = c.textContent.match(/^([\w./@()\[\]-]+\.[a-z]{1,5}):(\d+)(?:-(\d+))?$/);
      if (m && r.head) {
        const a = document.createElement("a");
        a.href = `${ghBase(r.repo)}/blob/${r.head}/${m[1]}#L${m[2]}${m[3] ? "-L" + m[3] : ""}`;
        a.target = "_blank";
        c.replaceWith(a);
        a.appendChild(c);
      }
    });
    return box.innerHTML;
  }
  function reviewStatus(phase) {
    const t = String(phase || "").toUpperCase();
    if (/READY/.test(t)) return "ready for you";
    if (/QA|TEST|REDO/.test(t)) return "agent is testing";
    if (/PREPAR|QUEUED|SETUP|START/.test(t)) return "preparing";
    if (/DONE/.test(t)) return "done";
    if (/APPROVED/.test(t)) return "";
    return t.toLowerCase().replace(/_/g, " ");
  }
  function sinceVerdict(guide) {
    const m = String(guide || "").match(/^Recheck:\s*(.+)$/m);
    if (!m) return '<div class="m">The agent is judging whether a re-check is worth it\u2026</div>';
    const worth = /worth/i.test(m[1]) && !/not needed/i.test(m[1]);
    return `<div class="verdict ${worth ? "bad" : "ok"}">${worth ? "\u27F3 Re-check: " : "\u2713 No re-check needed: "}${esc(m[1].replace(/^(worth it|not needed)\s*[—-]\s*/i, ""))}</div>`;
  }
  function renderReviews(rev) {
    const items = rev ? rev.items.filter((it) => !/DONE/.test(it.Phase || "")) : [];
    const el = document.getElementById("revlist");
    reviewGridObserver.disconnect();
    const full = new Set([...el.querySelectorAll('.review-more[aria-expanded="true"]')].map((b) => b.closest("details").dataset.k));
    const open = new Set([...el.querySelectorAll("details[open]")].map((x) => x.dataset.k));
    const closed = new Set([...el.querySelectorAll("details:not([open])")].map((x) => x.dataset.k));
    const notes = Object.fromEntries([...el.querySelectorAll("textarea[data-n]")].map((t) => [t.dataset.n, t.value]));
    el.innerHTML = items.length ? items.map((it) => {
      const r = it._review || {}, n = r.number || String(it.PR || "").match(/\d+/)?.[0] || "";
      const ph = String(it.Phase || "").match(/[A-Z_]{4,}/)?.[0] || it.Phase || "";
      const url = prUrl(n, rev.repo);
      const shots = reviewShots(rev, it);
      const files = (r.files || []).map((f) => `<div><a href="${url}/files" target="_blank">${esc(f.path)}</a> <span class="add">+${f.add}</span> <span class="del">-${f.del}</span></div>`).join("");
      const det = (k, title, body) => `<details data-k="${n}-${k}" ${open.has(n + "-" + k) || k === "shots" && !closed.has(n + "-" + k) ? "open" : ""}><summary>${title}</summary>${body}</details>`;
      const expanded = open.has(n + "-all") || (!r.approved || r.since) && !closed.has(n + "-all");
      return `<details class="card rev ${r.approved ? "done" : ""}" data-k="${n}-all" ${expanded ? "open" : ""}><summary class="revsum">
        <div class="revhead"><div><div class="t">${r.approved ? '<span class="pill p-ok appr">\u2713 Approved</span> ' : ""}${r.since ? `<span class="pill p-warn appr">changed since your approval</span> ` : ""}${esc(r.title || it["Last event"] || it.Item)}</div>
          <div class="m">${esc(r.author || "")} \xB7 ${esc(it.Issues || "")} \xB7 ${esc(r.branch || "")} \xB7 +${r.additions ?? "?"} \u2212${r.deletions ?? "?"} in ${(r.files || []).length} files \xB7 ${esc(it.Ports || "")}</div></div>
          ${reviewStatus(it.Phase) ? `<span class="pill ${/READY/.test(ph) ? "p-ok" : "p-warn"}">${esc(reviewStatus(it.Phase))}</span>` : ""}</div></summary>
        <div class="acts">${it._human && (it._human.url || (it._human.simulators || []).length) ? humanTestLinks(rev, it).replace(/<a class="pill sp s-check"[\s\S]*?<\/a>|<a class="testbtn rev"[\s\S]*?<\/a>/g, "") : ""}
          <a class="pill p-info" href="${url}" target="_blank">PR #${esc(n)} \u2197</a><a class="pill p-info" href="${url}/files" target="_blank">Files changed \u2197</a>${orcaLink(it._path)}${talkLinks(window.lastData, rev, it)}</div>
        ${shots ? det("shots", `Screenshots \xB7 ${(it._shots || []).length}${it._shot_run ? ` \xB7 ${esc(it._shot_run.replace("run-", "run "))}` : ""}${it._shot_pending ? " \xB7 a new run is being taken" : ""}`, `<div class="shots">${shots}</div><button type="button" class="review-more" hidden aria-expanded="${full.has(n + "-shots")}"></button>`) : it._shot_pending ? '<p class="muted">Screenshots are being taken\u2026</p>' : ""}
        ${r.since ? `<div class="since"><b>Changed since your approval</b> \xB7 <a href="${linkTarget(r.since.url)}" target="_blank">diff since approval \u2197</a>${sinceVerdict(r.guide)}
          <div class="files">${r.since.commits.map((c) => `<div>${esc(c.sha)} ${c.merge ? '<span class="m">merged the base branch into the branch (no own change)</span>' : esc(c.title)} <span class="m">${esc(c.author || "")}</span></div>`).join("")}</div>
          <div class="files m">${r.since.files.map((f) => `${esc(f.path)} <span class="add">+${f.add}</span> <span class="del">-${f.del}</span>`).join("<br>")}</div></div>` : ""}
        ${det("guide", "Review guide", `<div class="guide">${reviewGuide(r)}</div>`)}
        ${files ? det("files", `Changed files \xB7 ${(r.files || []).length}`, `<div class="files">${files}</div>`) : ""}
        <div class="approve">${r.approved ? '<span class="pill p-ok">\u2713 You approved this PR</span>' : `<textarea data-n="${n}" data-head="${esc(r.head)}" placeholder="Optional comment with the approval">${esc(notes[n] || "")}</textarea><button>\u2713 Approve on GitHub</button><span class="astate"></span>`}</div>
      </details>`;
    }).join("") : '<div class="card muted">No review requests right now. When a teammate asks you to review a PR, it shows here.</div>';
    el.querySelectorAll(".review-more").forEach((b) => reviewGridObserver.observe(b.previousElementSibling));
  }
  async function approvePr(n, btn) {
    if (!await confirm(`Approve PR #${n} on GitHub as you?`)) return;
    if (!btn.isConnected) return alert("The review changed. Check it and try again.");
    const box = btn.closest(".approve"), st = box.querySelector(".astate");
    btn.disabled = true;
    waiting(st, "approving\u2026");
    const r = await fetch(`/approve?item=review-${n}`, { method: "POST", headers: { "Content-Type": "application/json", "X-Mission-Control": "approve" }, body: JSON.stringify({ note: box.querySelector("textarea").value, head: box.querySelector("textarea").dataset.head }) });
    const text = await r.text();
    if (r.ok) {
      box.innerHTML = '<span class="pill p-ok">\u2713 You approved this PR</span>';
      const card = box.closest("details.rev");
      setTimeout(() => {
        card.open = false;
        card.classList.add("done");
      }, 1200);
    } else {
      st.textContent = text;
      btn.disabled = false;
    }
  }
  document.addEventListener("click", (e) => {
    const a = e.target.closest(".views a");
    if (!a) return;
    e.preventDefault();
    localStorage.setItem("view", a.dataset.view);
    if (window.lastData) keepTyping(() => renderView(window.lastData));
  });
  const NEED_LABEL = { phase: "", deploy: "deploy approval", deploy_failed: "deploy failed", ask: "Decision", watchdog: "watchdog" };
  function needLink(link2) {
    if (!allowedUrl(link2)) return "";
    const file = link2.match(/^(?:\.\/|\/(?!\/)(?:.*\/)?)?projects\/([^/]+)\/(board\.md|plans\/[^/]+\.md)$/);
    if (file) {
      const [, project, path] = file;
      if (path === "board.md") return `<a class="lnk" href="#${encodeURIComponent(project)}">View project</a>`;
      return `<a class="lnk" href="/plan?f=${encodeURIComponent(project + "/" + path)}" target="_blank">View plan \u2197</a>`;
    }
    const label = link2.startsWith("/") ? link2.split("/").pop() + " \u2197" : urlLabel(link2);
    return `<a class="lnk" href="${esc(link2)}" title="${esc(link2)}" target="_blank">${esc(label)}</a>`;
  }
  function readableTitle(text) {
    return String(text || "").replace(/^(?:feat|fix|perf|style|test|refactor|docs|build|chore|ci|revert)(?:\([^)]*\))?!?:\s*/i, "").replace(/^\[[A-Z]+-\d+\]\s*|\s*\[[A-Z]+-\d+\]$/g, "").replace(/^./, (c) => c.toUpperCase());
  }
  function boardKeys(p, it) {
    const keyRe = new RegExp(((REPOS[p.repo] || {}).tracker || {}).key_pattern || "[A-Z][A-Z0-9]*-\\d+", "g");
    return [...new Set(String(it.Issues || "").match(keyRe) || [])];
  }
  function trackerIssues(p, linked) {
    if (linked) {
      const rows = /* @__PURE__ */ new Map();
      for (const it of p.items) for (const key of boardKeys(p, it)) {
        if (!rows.has(key)) rows.set(key, taskTitle(p, it));
      }
      return [...rows].map(([key, title]) => `<div class="issue">${issueLink(key, "k", p.repo)}<span class="ti">${esc(title)}</span></div>`).join("") || '<div class="empty">No issues linked on this board.</div>';
    }
    return p.issues === null ? '<div class="empty">The tracker cannot be read now.</div>' : (p.issues || []).map((i) => `<div class="issue ${["DONE", "CANCELED"].includes(i.state) ? "done" : ""}"><a class="k" href="${linkTarget(i.url)}" target="_blank">${esc(i.key)}</a>
        <span class="ti">${esc(i.title)}</span>${issuePill(i.state)}</div>`).join("") || '<div class="empty">No issues in the tracker project.</div>';
  }
  function sessionActivity(it) {
    if (!it._session) return "";
    const { at, state } = it._session;
    const time = new Date(at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
    const label = state === "running" ? "Agent working" : "Last agent activity";
    return `<div class="latest">${label} \xB7 ${esc(time)}${it._session.newer ? " \xB7 Newer than board update" : ""}</div>`;
  }
  function taskTitle(project, item) {
    const keys = String(item.Issues || "").match(/[A-Z]+-\d+/g) || [];
    const issue = project.issues?.find((i) => keys.includes(i.identifier || i.key));
    const number = String(item.PR || "").match(/#(\d+)/)?.[1];
    const pr = project.prs.find((p) => String(p.number) === number);
    return readableTitle(issue?.title || item._review?.title || pr?.title || item.Item.replace(/[-_]+/g, " "));
  }
  function needHtml(d, e) {
    const p = d.projects.find((x) => x.id === e.project), it = p && p.items.find((x) => x.Item === e.item);
    const state = e.phase ? e.phase.replace(/_/g, " ").toLowerCase() : NEED_LABEL[e.kind];
    const head = `${e.project_name ? `<span class="pill p-mute">${esc(e.project_name)}</span> ` : ""}${e.item ? `<b>${esc(it ? taskTitle(p, it) : readableTitle(e.item.replace(/[-_]+/g, " ")))}</b> ` : ""}` + (state ? `<span class="pill ${e.kind === "deploy_failed" ? "p-bad" : "p-warn"}">${esc(state)}</span> ` : "") + (it ? prLinks(it.PR, p.repo) : "") + orcaLink(e.path);
    const line = (text, link2) => `<div class="nw">${linkify(esc(text))} ${needLink(link2)}</div>`;
    const lines = line(e.text, e.link) + e.extra.map((x) => line(x.text, x.link)).join("");
    const test = e.test && p && it ? humanTestLinks(p, it) : "";
    return `${head}<div class="talkrow">${talkLinks(d, p, it)}</div>${lines}${test}${resolveBox(d, e)}`;
  }
  const statIcons = [
    "M3 13l3-9h12l3 9v6H3z M3 13h5l2 3h4l2-3h5",
    "M3 12h4l3-8 4 16 3-8h4",
    "M4 5h16v14H4z M4 10h16 M4 15h16 M9 5v14",
    "M6 8a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M6 8v8 M6 21a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M18 21a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5 M18 16V9q0-3-3-3h-4m3-3-3 3 3 3"
  ];
  const projectNav = document.getElementById("tabs");
  const tabList = projectNav.querySelector(".tablist");
  const picker = projectNav.querySelector("select");
  function fitTabs() {
    tabList.parentElement.classList.toggle("compact", tabList.childElementCount > 1 && tabList.scrollWidth > tabList.clientWidth);
  }
  new ResizeObserver(fitTabs).observe(tabList);
  picker.onchange = () => {
    location.hash = picker.value;
  };
  let lastTabs;
  function renderProjectTabs(projects, needs, current) {
    const active = projects.find((p) => p.id === current);
    projectNav.hidden = !active;
    if (!active) return;
    const tracker = active.tracker_url;
    const id = active.id === active.name ? "" : esc(active.id);
    const ref = tracker ? `<a href="${linkTarget(tracker)}" target="_blank" title="Open in tracker">${id || "Tracker"} \u2197</a>` : id;
    const html2 = projects.length === 1 ? `<h2>${esc(active.name)}</h2>` : projects.map((p) => {
      const attention = new Set(needs.filter((e) => e.project === p.id).map((e) => e.item || e.id)).size;
      const count = p.workers.filter((w) => !w.idle).length;
      const agents = count ? count + (count === 1 ? " agent" : " agents") : "";
      const label = esc([p.name, agents, attention ? attention + " pending" : ""].filter(Boolean).join(" \xB7 "));
      const selected = p.id === current;
      return `<a class="tab ${selected ? "on" : ""}" href="#${encodeURIComponent(p.id)}" aria-label="${label}" title="${label}" ${selected ? 'aria-current="page"' : ""}>
        ${esc(p.name)}${attention ? `<span class="tc warn">${attention}</span>` : ""}</a>`;
    }).join("");
    if (html2 === lastTabs?.html && ref === lastTabs?.ref) return;
    lastTabs = { html: html2, ref };
    projectNav.querySelector(".project-ref").innerHTML = ref;
    tabList.innerHTML = html2;
    picker.replaceChildren(...Array.from(tabList.querySelectorAll("a"), (a) => {
      const option = document.createElement("option");
      option.textContent = a.title;
      option.value = a.getAttribute("href");
      option.selected = a.classList.contains("on");
      return option;
    }));
    fitTabs();
  }
  function render(d, portfolio) {
    const needs = d.needs || [];
    const cap = document.getElementById("cap");
    cap.style.display = d.usage && d.usage.cap ? "block" : "none";
    if (d.usage && d.usage.cap) cap.textContent = `Usage cap: 5-hour window at ${d.usage.five_hour}% (cap at ${d.usage.cap_at}%). No new work starts until it drops below 80%.`;
    let agents = 0, prs = 0, items = 0;
    for (const p of d.projects) {
      agents += p.workers.filter((w) => !w.idle).length;
      prs += p.prs.filter((x) => x.state === "OPEN").length;
      items += p.active_count ?? p.items.length;
    }
    document.getElementById("stats").innerHTML = [
      [needs.length, "Needs you", needs.length ? "alert" : ""],
      [agents, "Agents running", ""],
      [items, "Items", ""],
      [prs, "Open PRs", ""]
    ].map(([n, l, c], i) => `<div class="stat ${c}"><div class="n">${n}</div><div class="l"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${statIcons[i]}"/></svg>${l}</div></div>`).join("");
    renderServices(d);
    document.getElementById("needs").innerHTML = needs.length ? needs.map((e) => `<div class="need"><div class="nb">${needHtml(portfolio, e)}</div></div>`).join("") : d.elsewhere ? `<div class="allclear">\u2713 Nothing about releases needs you. ${d.elsewhere} other item${d.elsewhere === 1 ? "" : "s"} in Projects.</div>` : '<div class="allclear">\u2713 Nothing needs you right now.</div>';
    if (d.projects.length === 1 && d.projects[0].id === "REVIEWS") {
      document.getElementById("projects").replaceChildren();
      return;
    }
    const ids = d.projects.map((p) => p.id);
    let current = decodeURIComponent(location.hash.slice(1)) || localStorage.getItem("project") || ids[0];
    if (!ids.includes(current)) current = ids[0];
    renderProjectTabs(d.projects, needs, current);
    if (!ids.length) {
      document.getElementById("projects").innerHTML = '<div class="empty card">No active work. Released items are in History.</div>';
      return;
    }
    document.getElementById("projects").innerHTML = d.projects.filter((p) => p.id === current).map((p) => {
      const used = /* @__PURE__ */ new Set();
      const prByNum = Object.fromEntries(p.prs.map((pr) => [String(pr.number), pr]));
      const cards = p.items.filter((it) => !it._in_history && !/^\s*DONE\b/.test(String(it.Phase || ""))).map((it) => {
        const ph = phaseOf(it.Phase);
        const agents2 = p.workers.filter((w) => w.item === it.Item);
        agents2.forEach((w) => used.add(w.id));
        const prs2 = [...String(it.PR || "").matchAll(/#(\d+)\b/g)].map((m) => m[1]);
        const prHtml = prs2.map((n) => {
          const pr = prByNum[n];
          const rel = pr?.release;
          const relPill = rel ? `<a class="relbtn ${rel.state === "failed" ? "bad" : rel.state === "approval" ? "ask" : ""}" href="${linkTarget(rel.url)}" target="_blank">${rel.state === "releasing" ? SPIN : '<span class="dot"></span>'}${rel.state === "failed" ? "Release failed \u2014 open the deploy run" : rel.state === "approval" ? "Prod deploy waits for your approval \u2014 approve it" : "Releasing \u2014 watch the deploy"} \u2197</a>` : "";
          return `<div class="pr"><a class="pill p-info" href="${prUrl(n, p.repo)}" target="_blank">PR #${n} \u2197</a>${pr ? prPills(pr) : ""}</div>${pr && pr.title ? `<a class="prtitle" href="${prUrl(n, p.repo)}" target="_blank">${esc(pr.title)}</a>` : ""}${relPill}`;
        }).join("") || '<div class="empty">No PR yet.</div>';
        const issues = boardKeys(p, it);
        const issueHtml = issues.map((k) => issueLink(k, void 0, p.repo)).join(" ");
        const agentHtml = agents2.map((w) => `<div class="agent"><span class="ad ${w.live === "live" ? "live" : "other"}"></span>
          <div style="flex:1"><div class="t">${esc(w.title.split(":").slice(1).join(":").trim() || w.title)}</div><div class="w">${w.idle ? "idle (kept)" : esc(w.live)}</div></div>${agentLink(w)}</div>`).join("") || '<div class="empty">No agent running.</div>';
        const ws = String(it.Worktree || it["Orca workspace (branch)"] || "").split("/").pop();
        const st = ph.index >= 0 ? stageIndex(PHASES[ph.index]) : -1;
        const finished = st === STAGES.length - 1 || /DONE|MERGED|RELEASED|VERIFIED/.test(String(it.Phase || ""));
        const early = st >= 0 && st <= 1;
        const plans = it._plans || [];
        const show = {
          pr: !early || prs2.length > 0,
          agents: !finished && agents2.length > 0,
          plans: plans.length > 0,
          tracker: !finished && issues.length > 0 && (early || ph.side),
          shots: (it._shots || []).length > 0,
          wait: !finished,
          ws: !finished
        };
        return `<div class="box">
          <div class="top"><span class="name" data-item="${esc(it.Item)}" title="${esc(it.Item)}">${esc(taskTitle(p, it))}</span>${phasePill(it.Phase, ph)}${costPill(it._cost)}<span style="margin-left:auto">${orcaLink(it._path)}</span></div>
          ${pipeline(ph, it)}
          ${/OWNER_TRY|HUMAN_TEST/.test(String(it.Phase || "")) ? humanTestLinks(p, it) : ""}
          ${show.wait ? `<div class="wait">${linkify(esc(it["Waiting for"] || ""))}</div>` : ""}
          ${show.wait && it._latest ? `<div class="latest"><time>${esc(it._latest.at.startsWith((/* @__PURE__ */ new Date()).toLocaleDateString("sv")) ? it._latest.at.slice(11) : it._latest.at.slice(5, 10).replace("-", ".") + " " + it._latest.at.slice(11))}</time> ${linkify(esc(it._latest.text.slice(0, 280)))}</div>` : ""}
          ${show.wait ? sessionActivity(it) : ""}
          ${(it.ship_blockers || []).length ? `<div class="blockers" title="${esc((it.label_blockers || []).length ? "Not labelled: " + it.label_blockers.join("; ") : "")}"><b>Not queued yet:</b> ${it.ship_blockers.map(esc).join(" \xB7 ")}</div>` : ""}
          ${show.pr ? `<div class="sub"><h4>Pull request</h4>${prHtml}</div>` : ""}
          ${show.agents ? `<div class="sub"><h4>Agents</h4>${agentHtml}</div>` : ""}
          ${show.shots ? `<details class="sub shotbox" data-sk="${esc(p.id + "/" + it.Item)}" ${SHOTS_CLOSED.has(p.id + "/" + it.Item) ? "" : "open"}><summary><h4>Screenshots \xB7 ${it._shots.length}${it._shot_run ? ` \xB7 ${esc(it._shot_run.replace("run-", "run "))}` : ""}${it._shot_pending ? " \xB7 a new run is being taken" : ""}</h4></summary><div class="shots">${it._shots.map((f) => {
          const u = "/shot?f=" + encodeURIComponent(p.id + "/screenshots/" + it.Item + "/" + f);
          const cap2 = f.replace(/\.\w+$/, "").replace(/^\d+[-_]/, "").replace(/[-_]/g, " ");
          return `<a href="${u}" data-cap="${esc(cap2)}"><img loading="lazy" ${shotAttribute}="${u}" alt="${esc(cap2)}"><span>${esc(cap2)}</span></a>`;
        }).join("")}</div></details>` : ""}
          ${show.plans ? `<div class="sub"><h4>Plans and reviews</h4><div class="plans">${(it._plans || []).map((f) => `<a class="pill sp" href="/plan?f=${encodeURIComponent(p.id + "/plans/" + f)}" target="_blank">${esc(f.replace(String(it.Item) + "-", "").replace(/\.md$/, ""))} \u2197</a>`).join("")}</div></div>` : ""}
          ${show.tracker ? `<div class="sub"><h4>Issues</h4><div>${issueHtml}</div></div>` : ""}
          ${show.ws && ws ? `<div class="ws">workspace \xB7 ${esc(ws.slice(0, 60))}</div>` : ""}
        </div>`;
      }).join("") || '<div class="empty">No items.</div>';
      const others = p.workers.filter((w) => !used.has(w.id));
      const othersHtml = others.length ? `<h2 style="margin-top:16px">Other agents</h2><div class="card">${others.map((w) => `<div class="agent"><span class="ad ${w.live === "live" ? "live" : "other"}"></span><div style="flex:1"><div class="t">${esc(w.title)}</div><div class="w">${esc(w.workspace)} \xB7 ${esc(w.live)}</div></div>${agentLink(w)}</div>`).join("")}</div>` : "";
      const linked = p.issues === null && !p.tracker_project && !p.tracker_url;
      const logHtml = [...p.log].reverse().map((l) => {
        const m = l.match(/^(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})?\s*(.*)$/);
        return `<li>${m && m[2] ? `<time>${m[2]}</time>` : ""}${linkify(esc(m ? m[3] : l))}</li>`;
      }).join("");
      return `<div class="project">
        <div class="boxes">${cards}</div>
        ${othersHtml}
        <div class="grid" style="margin-top:16px">
          <div><h2>Recent activity</h2><ul class="log">${logHtml}</ul></div>
          <div><h2>${linked ? "Issues on this board" : "All tracker issues"}</h2><div class="card issues">${trackerIssues(p, linked)}</div></div>
        </div></div>`;
    }).join("");
  }
  window.addEventListener("hashchange", () => {
    localStorage.setItem("project", decodeURIComponent(location.hash.slice(1)));
    if (window.lastData) keepTyping(() => renderView(window.lastData));
  });
  function fieldKey(f) {
    const box = f.closest("[data-ids]");
    return box ? "resolve:" + box.dataset.ids : f.dataset.n ? "note:" + f.dataset.n : null;
  }
  const drafts = /* @__PURE__ */ new Map();
  function recipientKey(f) {
    const box = f.closest(".resolve");
    return box && JSON.stringify([box.dataset.project, box.dataset.agent, box.dataset.line, box.dataset.revision]);
  }
  function keepTyping(render2) {
    let focus = null;
    document.querySelectorAll("input[type=text], textarea").forEach((f) => {
      const k = fieldKey(f);
      if (!k) return;
      if (f.value) {
        if (!f.closest("[data-changed]")) drafts.set(k, { value: f.value, recipient: recipientKey(f) });
      } else drafts.delete(k);
      if (f === document.activeElement) focus = { k, start: f.selectionStart, end: f.selectionEnd };
    });
    render2();
    document.querySelectorAll("input[type=text], textarea").forEach((f) => {
      const k = fieldKey(f);
      if (!k) return;
      const draft = drafts.get(k), box = f.closest(".resolve");
      if (draft && !f.value) f.value = draft.value;
      if (box && draft && draft.recipient !== recipientKey(f)) box.dataset.changed = "true";
      if (box) replyState(box);
      if (focus && focus.k === k) {
        f.focus();
        f.setSelectionRange(focus.start, focus.end);
      }
    });
  }
  document.addEventListener("click", (e) => {
    const a = e.target.closest('a[href^="/agent?"], a[href^="/open?"], a[href^="/sim?"], a[href^="/testtab?"]');
    if (!a) return;
    e.preventDefault();
    if (a.querySelector(".spin")) return;
    a.insertAdjacentHTML("afterbegin", '<span class="spin" aria-hidden="true"></span>');
    const path = a.getAttribute("href");
    fetch(path, { method: "POST", headers: { "X-Mission-Control": path.slice(1, path.indexOf("?")) } }).then((r) => r.ok ? null : r.text().then((t) => alert(t || "Orca could not open it"))).catch((err) => alert("Could not refresh Mission Control: " + err)).finally(() => a.querySelector(".spin")?.remove());
  });
  async function refresh() {
    try {
      const r = await fetch("/api", { cache: "no-store" });
      if (r.status === 503) {
        document.getElementById("updated").textContent = "Loading projects and pull requests\u2026";
        document.getElementById("dot").classList.add("stale");
        return;
      }
      if (!r.ok) throw Error("HTTP " + r.status);
      const d = await r.json();
      if (window.pageVersion && d.version && d.version !== window.pageVersion && location.reload) {
        location.reload();
        return;
      }
      window.pageVersion = window.pageVersion || d.version;
      if (d.phase_table) {
        PHASES = d.phase_table.order;
        ALIAS = d.phase_table.aliases;
        SIDES = d.phase_table.side;
        SIDE_ALIAS = d.phase_table.side_aliases || {};
        DRIVERS = Object.fromEntries(d.phase_table.steps.map((st) => [st.name, st.driver]));
      }
      for (const key of answered) {
        if (!(d.needs || []).some((e) => JSON.stringify(e.ids) === key)) answered.delete(key);
      }
      window.lastData = d;
      keepTyping(() => renderView(d));
      document.getElementById("err").style.display = "none";
      const now = Date.now() / 1e3;
      const stale = !(d.at > 0) || now - d.at > 90;
      const late = !d.dry && d.watchdogAt && now - d.watchdogAt > 600;
      const missing = !d.dry && d.watchdogAt === null;
      const errors = Object.keys(d.errors || {}).filter((key) => key !== "usage");
      const status = d.syncing ? "Refreshing\u2026" : stale ? "Stale" : late ? "Watchdog overdue" : missing ? "Watchdog unverified" : errors.length ? "Partial" : "Live";
      document.getElementById("dot").classList.toggle("stale", status !== "Live");
      const updated = document.getElementById("updated");
      const stamp = new Date(d.at * 1e3);
      const when = d.syncing ? "Saved " + stamp.toLocaleString() : stamp.toLocaleTimeString();
      updated.textContent = status + (d.at && !d.local_only ? " \xB7 " + when : "");
      updated.title = [
        d.syncing && "Showing a read-only preview. Actions resume after refresh.",
        stale && "No fresh dashboard data in 90 seconds.",
        late && "Last watchdog check " + new Date(d.watchdogAt * 1e3).toLocaleTimeString(),
        missing && "No watchdog check recorded for this home.",
        errors.length && "Unavailable sources: " + errors.join(", ")
      ].filter(Boolean).join(" ");
    } catch (e) {
      const el = document.getElementById("err");
      el.textContent = "Could not refresh Mission Control: " + e;
      el.style.display = "block";
      document.getElementById("dot").classList.add("stale");
      document.getElementById("updated").textContent = "Offline";
    }
  }
  refresh();
  interval(refresh, 15e3);
  return { refresh, redraw: () => keepTyping(() => renderView(window.lastData)), renderMarkdown };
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
body{margin:0;color:var(--fg);background:var(--bg);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Inter",system-ui,sans-serif;overflow-wrap:anywhere;-webkit-font-smoothing:antialiased}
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
header,.views,.updated,.views a,.top,.relhead,.testrow,.agent,.pr,.plans,.live,.svchead,.talkrow,.resolve,.acts,.approve,.rel .latest,.pills{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
header{gap:10px;min-height:74px;padding:14px 0;margin-bottom:22px;border-bottom:1px solid var(--line)}
.logo{width:31px;height:31px;border-radius:9px;display:grid;place-items:center;background:var(--action);color:var(--on-action)}
.views{margin-left:clamp(6px,2.4vw,36px);gap:3px}
.views a{justify-content:center;flex-wrap:nowrap;color:var(--muted);font-size:13px;font-weight:550;padding:7px 12px;gap:7px;border-radius:7px;text-decoration:none}
.views a:hover{color:var(--fg);background:var(--soft)}
.views a.on{background:var(--accent-soft);color:var(--accent)}
.tc:empty{display:none}
.tc{border-radius:5px;font:550 11px/18px -apple-system,system-ui,sans-serif;padding:0 6px;background:var(--soft);color:var(--text);font-variant-numeric:tabular-nums}
.updated{margin-left:auto;font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap}
.dot,.ad{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--ok);flex:none}
.dot.stale,.ad.other{background:var(--warn)}
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border:1px solid var(--line);border-radius:var(--radius);background:var(--card);margin-bottom:26px;padding:16px 0}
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
.resolve input,.approve textarea{flex:1;min-width:0;padding:7px 11px;font-size:13px;line-height:18px;border:1px solid var(--line);background:var(--bg);border-radius:7px}
::placeholder{color:var(--muted)}
.resolve input:focus,.approve textarea:focus{outline:2px solid var(--accent-soft);border-color:var(--accent)}
.rstate,.astate{color:var(--muted);font-size:12px}
.resolve .rstate{flex-basis:100%;font-size:11.5px;color:var(--muted)}
.reply-action{position:relative;display:inline-flex}
.reply-tip{position:absolute;z-index:3;right:0;bottom:calc(100% + 6px);width:min(252px,calc(100vw - 56px));padding:9px 11px;background:var(--soft);border:1px solid var(--edge);border-radius:8px;box-shadow:0 4px 16px #0002;color:var(--fg);font-size:12px;visibility:hidden}
.reply-action:is(:hover,:focus-within) .reply-tip{visibility:visible}
.resolve .respond{background:var(--action);color:var(--on-action);border-color:transparent}
.resolve .respond:hover:not(:disabled){color:var(--on-action);filter:brightness(1.08)}
button,.testbtn,.relbtn{display:inline-flex;align-items:center;justify-content:center;gap:6px;border:1px solid var(--edge);background:var(--soft);font-size:12.5px;font-weight:550;line-height:18px;padding:7px 12px;border-radius:7px;text-decoration:none;white-space:nowrap}
button:not(:disabled):hover,.testbtn:hover,.relbtn:hover{border-color:var(--accent);color:var(--accent);text-decoration:none}
.approve button,.rel button.go,.testbtn{background:var(--action);border-color:transparent;color:var(--on-action)}
.approve button:hover:not(:disabled),.rel button.go:hover:not(:disabled),.testbtn:hover{color:var(--on-action);filter:brightness(1.08)}
.relbtn,.rel button.back{background:var(--warn-soft);color:var(--warn);border-color:transparent}
.rel button.back:hover:not(:disabled){color:var(--warn)}
.relbtn,.testbtn{white-space:normal;max-width:100%}.relbtn .dot{background:currentColor}
.relbtn.bad,.err{background:var(--bad-soft);color:var(--bad)}
.err{display:none;padding:12px;margin-bottom:16px;border-radius:8px}
#dry{background:var(--warn-soft);color:var(--warn)}
.spin{display:inline-block;width:.9em;height:.9em;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;vertical-align:-.1em;margin-right:6px}
@media(prefers-reduced-motion:no-preference){.spin{animation:spin .85s linear infinite}}
@keyframes spin{to{transform:rotate(360deg)}}

/* Keep the project links measurable while the smaller picker is in use. */
.tabs{display:flex;align-items:center;gap:16px;margin-bottom:14px;border-bottom:1px solid var(--line)}
.tabs[hidden]{display:none}
.switcher{position:relative;min-width:0;flex:1}
.tablist{display:flex;gap:22px;overflow:hidden}
.tab{display:flex;align-items:center;gap:6px;flex:none;white-space:nowrap;padding:8px 0;border-bottom:2px solid transparent;color:var(--muted);font-size:12.5px;font-weight:500}
.tab:hover{text-decoration:none;color:var(--fg)}.tab:focus-visible{outline-offset:-2px}
.tab.on{color:var(--accent);border-color:var(--accent);font-weight:600}
.tc.warn{background:var(--warn-soft);color:var(--warn)}
.tab .tc{font-size:11px;line-height:16px;min-width:16px;text-align:center;padding:0 4px;border-radius:5px}
.switcher select{display:none;width:100%;max-width:320px;background:var(--card);color:var(--fg);border:1px solid var(--edge);padding:6px 9px;border-radius:7px;cursor:pointer;font-size:13px;font-weight:550}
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
.box h4,.dg .gh{margin:0 0 7px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.055em}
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
.node{display:grid;place-items:center;align-self:flex-start;border-radius:50%;margin-top:3px;width:11px;height:11px;border:1px solid var(--edge);flex:none;font-size:9px;font-weight:700;line-height:1}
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
.log li:before{content:'';position:absolute;left:-4px;top:6px;width:7px;height:7px;border-radius:50%;background:var(--edge)}
.log time{font-weight:500;margin-right:7px;color:var(--muted);font-variant-numeric:tabular-nums}
.pill{display:inline-flex;align-items:center;gap:4px;max-width:100%;padding:2px 7px;border-radius:5px;font-size:11.5px;font-weight:550;line-height:1.55;color:var(--text);background:var(--soft)}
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
.rev .since,.rel .warn{background:var(--warn-soft);color:var(--warn);padding:10px;border-radius:7px;margin:8px 0;font-size:13px}
.rev .appr{margin-right:5px}
.rev .verdict{margin:6px 0;font-weight:600}
.shotbox>summary h4{margin:0}
.shotbox[open]>summary{margin-bottom:10px}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(168px,100%),1fr));align-items:start;gap:12px}
.shots a{display:grid;grid-template-columns:minmax(0,1fr);gap:5px;color:var(--muted);font-size:12px;text-decoration:none}
.shots img{width:100%;height:auto;aspect-ratio:auto 16/10;object-fit:contain;border-radius:7px;border:1px solid var(--line)}
.shots a:hover img{border-color:var(--accent)}
.shots span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#lightbox{position:fixed;inset:0;background:#080a0fea;display:none;flex-direction:column;align-items:center;justify-content:center;gap:10px;z-index:50;cursor:zoom-out;padding:22px;color:white}
#lightbox.on{display:flex}
.lbimage{min-height:0;width:100%;overflow:auto;flex:1}
.lbimage img{width:100%;height:100%;object-fit:contain;cursor:zoom-in}
.lbimage.zoom img{width:auto;height:auto;min-width:100%;min-height:100%;cursor:zoom-out}
.lbtools{display:flex;align-items:center;gap:12px;font-size:12px;text-align:center}
.lbtools button{flex:none}
body:has(#lightbox.on){overflow:hidden}
.lbnav{background:#242934;color:white;border:1px solid #444d5e;position:fixed;top:50%;transform:translateY(-50%);width:46px;height:46px;border-radius:50%;font-size:28px}
.lbnav.prev{left:16px}.lbnav.next{right:16px}
.relhead{margin-bottom:12px}
.relhead .jump{margin-left:auto;background:none;border:0;color:var(--accent);padding:0}
.rel .live,.rel .latest{font-size:13px;color:var(--text);margin:8px 0}
.rel .latest{margin:12px 0}
.relpr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:5px 12px;padding:12px 0;border-top:1px solid var(--line)}
.relpr.ships{background:var(--accent-soft);box-shadow:inset 3px 0 var(--accent);padding-left:12px}
.relpr .t{font-weight:550;font-size:13.5px}
.relpr .why{max-width:260px;color:var(--muted);text-align:right;font-size:12px}
.relpr .acts{justify-content:flex-end}
.relpr .pills{gap:5px;margin-top:4px}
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
  document.body.innerHTML = '\n<div class="wrap">\n  <header>\n    <div class="logo"><svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3" fill="currentColor" stroke="none" /><ellipse cx="12" cy="12" rx="11" ry="5" transform="rotate(-38 12 12)" /><path d="M5 11a7 7 0 0 1 11-5M19 13a7 7 0 0 1-11 5" /></svg></div>\n    <h1>Mission Control</h1>\n    <nav class="views" aria-label="Main views"><a href="#" data-view="projects">Projects</a><a href="#" data-view="reviews" id="nav-reviews">Reviews <span id="revcount" class="tc warn"></span></a><a href="#" data-view="releases" id="nav-releases">Releases</a><a href="#" data-view="history">History</a></nav>\n    <span id="mode" class="pill p-mute" style="display:none"></span>\n    <div class="updated"><span class="dot" id="dot"></span><span id="updated"><span class="spin" aria-hidden="true"></span>loading\u2026</span></div>\n  </header>\n  <section id="startup" hidden></section>\n  <div class="err" id="dry">Preview \xB7 You can browse projects and reviews. Replies, approvals and deployments are disabled.</div>\n  <div class="err" id="err"></div>\n  <div class="err" id="cap"></div>\n  <div class="stats" id="stats"></div>\n  <section><h2>Needs you</h2><div id="needs" class="needs"></div></section>\n  <nav id="tabs" class="tabs" aria-label="Projects">\n    <div class="switcher"><div class="tablist"></div><select aria-label="Select project"></select></div>\n    <div class="project-ref"></div>\n  </nav>\n  <div id="projects"></div>\n  <section id="history" style="display:none"><h2>Finished work</h2><div id="histlist"></div></section>\n  <section id="reviews" style="display:none">\n    <div class="review-heading">\n      <h2>Team reviews</h2>\n      <button id="check-reviews" type="button" disabled aria-describedby="check-status">Check for updates</button>\n      <span class="muted" id="check-status" role="status"></span>\n    </div>\n    <div id="revlist"></div>\n  </section>\n  <section id="releases" style="display:none"><div class="relhead"><h2 style="margin:0">Production releases</h2><button class="jump">Rollback \u2193</button></div><div id="rellist"></div><h2 id="rollback-title" style="margin-top:22px">Rollback</h2><div id="rollback"></div></section>\n  <section id="actions-sec"><h2>Actions</h2><div class="m" style="margin-bottom:6px">Every write Mission Control made outside this machine, newest first, with how to undo it.</div><div id="actions"></div></section>\n  <section><h2>Services and ports</h2><div id="services"></div></section>\n</div>\n';
  return start({ ...platform, shotAttribute: "data-shot" });
}
export {
  mount
};
