// OpenLauncher for macOS: a modern look for E-Sys's own window (Settings > Modern look). Loaded by esys/macos.js once
// FlatLaf is set. Only what's on screen changes: E-Sys keeps its components, actions and files.
//
// 1. Icons. E-Sys's GIFs are replaced by line icons, drawn here (so they're sharp on Retina and follow light/dark).
//    E-Sys's icons are recognised by their file name; the button or label keeps everything else.
// 2. Sidebar. E-Sys's navigation bar (com.bmw.esys.gui.outlookbar) is hidden and a Mac-style source list takes its place.
//    A row presses E-Sys's own (hidden) button, and the row E-Sys marks as open is the one that's highlighted.
// 3. A clean-up of everything E-Sys draws itself: etched and bevelled frames become hairlines, fields and labels with
//    fixed Windows colours get colours that fit the theme, and what can be dragged gets a visible bar. Modules E-Sys builds with JavaFX get esys/look-fx.css.
(function (h) {
  var Sw = javax.swing, Awt = java.awt, Color = Awt.Color, UIM = Sw.UIManager;
  var dark = h.dark, note = h.note, E = h.E;
  var UIResource = javax.swing.plaf.UIResource, BF = Sw.BorderFactory;
  var Line = Java.type("com.formdev.flatlaf.ui.FlatLineBorder");
  var Rect = java.awt.geom.Rectangle2D.Double, Round = java.awt.geom.RoundRectangle2D.Double,
      Oval = java.awt.geom.Ellipse2D.Double, Arc = java.awt.geom.Arc2D.Double, Path = java.awt.geom.Path2D.Double;

  function rgb(d, l) { return new Color(dark ? d : l); }
  var C = {
    side: rgb(0x262628, 0xF0F0F2), hairline: rgb(0x3A3A3C, 0xD8D8DC), text: rgb(0xE4E4E6, 0x1D1D1F),
    dim: rgb(0x98989D, 0x6E6E73), icon: rgb(0xB4B4BA, 0x55555A), hover: rgb(0x303033, 0xE6E6E9),
    row: rgb(0x282828, 0xFFFFFF), stripe: rgb(0x303032, 0xF4F5F5), select: rgb(0x3F3F43, 0xDADADE), accent: rgb(0x409CFF, 0x0A6CFF),
    green: rgb(0x32D158, 0x248A3D), red: rgb(0xFF6961, 0xC9342B), orange: rgb(0xFFB340, 0xB25000), blue: rgb(0x6CB4FF, 0x0A5CD6)
  };
  // Muted colours for folders and modules, each with one meaning. Red and orange stay for errors and warnings.
  var T = {
    steel: rgb(0x8FA9C4, 0x55708C), cobalt: rgb(0x5E9EE6, 0x2467B5), violet: rgb(0xA594E8, 0x6A53BE),
    teal: rgb(0x4FBFB3, 0x14807A), brass: rgb(0xCDB067, 0x8A6A14), grey: rgb(0x85858B, 0x8A8A90)
  };

  // ------------------------------------------------------------------ 1. icons, on a 24 x 24 grid
  // l: line x,y,...  p: closed line  r: rounded rectangle x,y,w,h,arc  o: circle x,y,r  d: filled circle  a: arc x,y,r,start,extent
  var DOC = ["p", 6, 3, 14, 3, 19, 8, 19, 21, 6, 21], FOLD = ["l", 14, 3, 14, 8, 19, 8];
  var STAR = ["p", 12, 3.2, 14.7, 8.9, 21, 9.7, 16.4, 14, 17.6, 20.3, 12, 17.2, 6.4, 20.3, 7.6, 14, 3, 9.7, 9.3, 8.9];
  var LENS = ["o", 10.5, 10.5, 6.5], HANDLE = ["l", 15.3, 15.3, 20.5, 20.5];
  var G = {
    calc:     [["r", 5, 3, 14, 18, 3], ["l", 8.5, 7.5, 15.5, 7.5], ["d", 9, 12, 1.1], ["d", 12, 12, 1.1], ["d", 15, 12, 1.1], ["d", 9, 16.5, 1.1], ["d", 12, 16.5, 1.1], ["d", 15, 16.5, 1.1]],
    key:      [["o", 8, 15.5, 4.5], ["l", 11.3, 12.2, 19.5, 4], ["l", 15.5, 8, 18.5, 11]],
    cert:     [["o", 12, 9, 5.5], ["l", 8.7, 13.8, 7.5, 21, 12, 18.5, 16.5, 21, 15.3, 13.8]],
    shield:   [["p", 12, 3, 19.5, 5.8, 19.5, 11.5, 17.5, 16.5, 12, 21, 6.5, 16.5, 4.5, 11.5, 4.5, 5.8], ["l", 8.8, 11.8, 11.2, 14.2, 15.4, 9.6]],
    lock:     [["r", 5, 11, 14, 10, 3], ["a", 12, 8.5, 4, 0, 180], ["l", 8, 8.5, 8, 11], ["l", 16, 8.5, 16, 11]],
    bolt:     [["p", 13.5, 3, 5.5, 13.5, 11.5, 13.5, 10.5, 21, 18.5, 10.5, 12.5, 10.5]],
    play:     [["o", 12, 12, 9], ["p", 10, 8.3, 16, 12, 10, 15.7]],
    car:      [["p", 3, 17, 3, 12.5, 5, 11.5, 7, 6.5, 17, 6.5, 19, 11.5, 21, 12.5, 21, 17], ["l", 5, 11.5, 19, 11.5], ["d", 7, 14.3, 1.1], ["d", 17, 14.3, 1.1], ["l", 5.5, 17, 5.5, 19.5], ["l", 18.5, 17, 18.5, 19.5]],
    code:     [["l", 8, 6.5, 2.5, 12, 8, 17.5], ["l", 16, 6.5, 21.5, 12, 16, 17.5], ["l", 13.8, 4.5, 10.2, 19.5]],
    check:    [["o", 12, 12, 9], ["l", 8, 12.3, 10.9, 15.2, 16.2, 9.2]],
    docplus:  [DOC, FOLD, ["l", 12.5, 11.5, 12.5, 17.5], ["l", 9.5, 14.5, 15.5, 14.5]],
    doccheck: [DOC, FOLD, ["l", 9.3, 14.5, 11.7, 16.9, 15.8, 12.2]],
    doctext:  [DOC, FOLD, ["l", 9.5, 12.5, 15.5, 12.5], ["l", 9.5, 16.5, 15.5, 16.5]],
    truck:    [["r", 2.5, 6, 11.5, 10.5, 2], ["l", 14, 9.5, 18, 9.5, 21.5, 13, 21.5, 16.5, 14, 16.5], ["o", 7, 18, 2], ["o", 17.5, 18, 2]],
    map:      [["p", 3, 6.5, 9, 4, 15, 6.5, 21, 4, 21, 17.5, 15, 20, 9, 17.5, 3, 20], ["l", 9, 4, 9, 17.5], ["l", 15, 6.5, 15, 20]],
    pulse:    [["l", 2.5, 12, 7, 12, 9.8, 5, 14.2, 19, 17, 12, 21.5, 12]],
    list:     [["l", 9, 6, 20, 6], ["l", 9, 12, 20, 12], ["l", 9, 18, 20, 18], ["d", 4.8, 6, 1.3], ["d", 4.8, 12, 1.3], ["d", 4.8, 18, 1.3]],
    filter:   [["l", 4, 6.5, 20, 6.5], ["l", 7, 12, 17, 12], ["l", 10, 17.5, 14, 17.5]],
    tree:     [["r", 9, 3, 6, 5, 2], ["r", 3, 16, 6, 5, 2], ["r", 15, 16, 6, 5, 2], ["l", 12, 8, 12, 12], ["l", 6, 16, 6, 12, 18, 12, 18, 16]],
    layers:   [["p", 12, 3.5, 21, 8.5, 12, 13.5, 3, 8.5], ["l", 3, 12.3, 12, 17.3, 21, 12.3], ["l", 3, 16, 12, 21, 21, 16]],
    sliders:  [["l", 3, 7, 12, 7], ["l", 17, 7, 21, 7], ["o", 14.5, 7, 2.5], ["l", 3, 17, 7, 17], ["l", 12, 17, 21, 17], ["o", 9.5, 17, 2.5]],
    chip:     [["r", 6, 6, 12, 12, 2.5], ["l", 9.5, 6, 9.5, 3], ["l", 14.5, 6, 14.5, 3], ["l", 9.5, 21, 9.5, 18], ["l", 14.5, 21, 14.5, 18], ["l", 3, 9.5, 6, 9.5], ["l", 3, 14.5, 6, 14.5], ["l", 18, 9.5, 21, 9.5], ["l", 18, 14.5, 21, 14.5]],
    search:   [LENS, HANDLE],
    box:      [["p", 12, 3, 20, 7.3, 20, 16.7, 12, 21, 4, 16.7, 4, 7.3], ["l", 4, 7.3, 12, 11.7, 20, 7.3], ["l", 12, 11.7, 12, 21]],
    star:     [STAR],
    folder:   [["p", 3, 5.5, 9, 5.5, 11.2, 8, 21, 8, 21, 19, 3, 19]],
    app:      [["r", 3.5, 4.5, 17, 15, 3], ["l", 3.5, 9, 20.5, 9]],
    compare:  [["l", 3.5, 8.5, 19, 8.5], ["l", 15, 4.5, 19, 8.5, 15, 12.5], ["l", 20.5, 16, 5, 16], ["l", 9, 12, 5, 16, 9, 20]],
    disk:     [["p", 4, 4, 16.5, 4, 20, 7.5, 20, 20, 4, 20], ["l", 8, 4, 8, 8.8, 15, 8.8, 15, 4], ["l", 7.5, 20, 7.5, 13.5, 16.5, 13.5, 16.5, 20]],
    warn:     [["p", 12, 4, 21.5, 20, 2.5, 20], ["l", 12, 10, 12, 14.5], ["d", 12, 17.2, 1.1]],
    back:     [["l", 14.5, 5, 7.5, 12, 14.5, 19]],
    forward:  [["l", 9.5, 5, 16.5, 12, 9.5, 19]],
    up:       [["l", 5, 15, 12, 8, 19, 15]],
    down:     [["l", 5, 9, 12, 16, 19, 9]],
    plug:     [["l", 9, 3, 9, 8], ["l", 15, 3, 15, 8], ["p", 6, 8, 18, 8, 18, 12, 15, 15.5, 9, 15.5, 6, 12], ["l", 12, 15.5, 12, 21]],
    open:     [["p", 3, 5.5, 9, 5.5, 11.2, 8, 21, 8, 21, 19, 3, 19], ["l", 12, 16.5, 12, 11], ["l", 9.7, 13.2, 12, 11, 14.3, 13.2]],
    share:    [["l", 12, 14.5, 12, 3], ["l", 8, 7, 12, 3, 16, 7], ["l", 8, 10.5, 5, 10.5, 5, 21, 19, 21, 19, 10.5, 16, 10.5]],
    load:     [["l", 12, 3, 12, 14.5], ["l", 8, 10.5, 12, 14.5, 16, 10.5], ["l", 8, 8.5, 5, 8.5, 5, 21, 19, 21, 19, 8.5, 16, 8.5]],
    help:     [["o", 12, 12, 9], ["a", 12, 9.8, 2.6, 180, -230], ["l", 13.6, 11.9, 12, 13, 12, 14], ["d", 12, 16.9, 1.1]],
    info:     [["o", 12, 12, 9], ["l", 12, 11, 12, 16.5], ["d", 12, 7.8, 1.1]],
    refresh:  [["a", 12, 12, 8, 50, 290], ["l", 17.4, 2.8, 17.4, 6.6, 13.4, 6.6]],
    plus:     [["l", 12, 5, 12, 19], ["l", 5, 12, 19, 12]],
    trash:    [["l", 4, 6.5, 20, 6.5], ["l", 9, 6.5, 9, 3.5, 15, 3.5, 15, 6.5], ["l", 6, 6.5, 7, 21, 17, 21, 18, 6.5], ["l", 10.3, 10.5, 10.3, 17], ["l", 13.7, 10.5, 13.7, 17]],
    cross:    [["l", 6, 6, 18, 18], ["l", 18, 6, 6, 18]],
    copy:     [["r", 8, 8, 12.5, 12.5, 3], ["l", 5, 15.5, 3.5, 15.5, 3.5, 3.5, 15.5, 3.5, 15.5, 5]],
    paste:    [["r", 5, 5, 14, 16, 3], ["r", 9, 3, 6, 4, 2]],
    cut:      [["o", 6.5, 18, 2.8], ["o", 17.5, 18, 2.8], ["l", 8, 15.5, 16.5, 3.5], ["l", 16, 15.5, 7.5, 3.5]],
    edit:     [["p", 4, 20, 5, 15.5, 16, 4.5, 19.5, 8, 8.5, 19], ["l", 13.5, 7, 17, 10.5]],
    swap:     [["l", 7, 20, 7, 4, 3.5, 7.5], ["l", 7, 4, 10.5, 7.5], ["l", 17, 4, 17, 20, 13.5, 16.5], ["l", 17, 20, 20.5, 16.5]]
  };

  function shapeOf(o) {
    var k = o[0];
    if (k === "r") return new Round(o[1], o[2], o[3], o[4], o[5] * 1.6, o[5] * 1.6);
    if (k === "o" || k === "d") return new Oval(o[1] - o[3], o[2] - o[3], o[3] * 2, o[3] * 2);
    if (k === "a") return new Arc(o[1] - o[3], o[2] - o[3], o[3] * 2, o[3] * 2, o[4], o[5], 0);
    var p = new Path();
    p.moveTo(o[1], o[2]);
    for (var i = 3; i < o.length; i += 2) p.lineTo(o[i], o[i + 1]);
    if (k === "p") p.closePath();
    return p;
  }
  var stroke = new Awt.BasicStroke(1.7, Awt.BasicStroke.CAP_ROUND, Awt.BasicStroke.JOIN_ROUND);
  var shapes = {};
  // tint: 0-255, how strongly closed shapes are filled with the same colour
  function draw(g0, name, x, y, size, color, tint) {
    if (!shapes[name]) shapes[name] = G[name].map(function (o) { return { s: shapeOf(o), fill: o[0] === "d", body: /[pro]/.test(o[0]) }; });
    var g = g0.create();
    try {
      g.setRenderingHint(Awt.RenderingHints.KEY_ANTIALIASING, Awt.RenderingHints.VALUE_ANTIALIAS_ON);
      g.setRenderingHint(Awt.RenderingHints.KEY_STROKE_CONTROL, Awt.RenderingHints.VALUE_STROKE_PURE);
      g["translate(double,double)"](x, y); g.scale(size / 24, size / 24);
      if (tint) {
        g.setColor(new Color(color.getRed(), color.getGreen(), color.getBlue(), Math.round(tint * color.getAlpha() / 255) | 0));
        shapes[name].forEach(function (p) { if (p.body) g.fill(p.s); });
      }
      g.setColor(color); g.setStroke(stroke);
      shapes[name].forEach(function (p) { if (p.fill) g.fill(p.s); else g.draw(p.s); });
    } finally { g.dispose(); }
  }
  // box: the size E-Sys's own icon had (its layouts count on it); size: what's drawn, centred in it
  // badge: a dot in the corner, in that colour
  function icon(name, box, size, color, badge) {
    return new Sw.Icon({
      getIconWidth: function () { return box; },
      getIconHeight: function () { return box; },
      paintIcon: function (c, g, x, y) {
        var off = c && !c.isEnabled(), col = color || C.icon;
        if (off) col = new Color(col.getRed(), col.getGreen(), col.getBlue(), 90);
        draw(g, name, x + (box - size) / 2, y + (box - size) / 2, size, col);
        if (badge) {
          var g2 = g.create();
          g2.setRenderingHint(Awt.RenderingHints.KEY_ANTIALIASING, Awt.RenderingHints.VALUE_ANTIALIAS_ON);
          g2.setColor(badge); g2.fill(new Oval(x + box - 7, y + box - 7, 6, 6)); g2.dispose();
        }
      }
    });
  }

  // The trees' plain folders and files. In the coding tree esys/values.js says what a row is ("ocm.kind" on its label).
  var KINDS = { group: T.violet, fn: T.cobalt, read: T.teal, option: T.grey };
  function paper(name, color, second, badge) {
    return new Sw.Icon({
      getIconWidth: function () { return 16; },
      getIconHeight: function () { return 16; },
      paintIcon: function (c, g, x, y) {
        var kind = !color && c instanceof Sw.JComponent ? c.getClientProperty("ocm.kind") : null;
        var col = color || KINDS[kind] || (name === "folder" ? T.steel : C.icon), tint = name === "folder" ? 140 : 60;
        if (c && !c.isEnabled()) { col = new Color(col.getRed(), col.getGreen(), col.getBlue(), 90); }
        if (!second) draw(g, name, x + 0.5, y + 0.5, 15, col, tint);
        else [[0, col], [8, second]].forEach(function (half) {           // two states in one icon: half and half
          var g2 = g.create(); g2.clipRect(x + half[0], y, 8, 16);
          draw(g2, name, x + 0.5, y + 0.5, 15, half[1], tint + 30); g2.dispose();
        });
        if (badge) {
          var g3 = g.create();
          g3.setRenderingHint(Awt.RenderingHints.KEY_ANTIALIASING, Awt.RenderingHints.VALUE_ANTIALIAS_ON);
          g3.setColor(badge); g3.fill(new Oval(x + 9, y + 9, 6, 6)); g3.dispose();
        }
      }
    });
  }

  // E-Sys's icon files -> [icon, colour]
  var FILES = {
    "back": ["back"], "forward": ["forward"], "left_arrow": ["back"], "right_arrow": ["forward"], "up": ["up"], "down": ["down"],
    "uparrow": ["up"], "downarrow": ["down"], "connect": ["plug"], "connectoff": ["plug", "green"], "log": ["doctext"],
    "logviewer": ["doctext"], "open": ["open"], "openfile": ["open"], "save": ["disk"], "savefile": ["disk"], "export": ["share"],
    "import": ["load"], "help": ["help"], "info": ["info"], "refresh": ["refresh"], "reload": ["refresh"], "reset": ["refresh"],
    "add": ["plus"], "new": ["docplus"], "newfile": ["docplus"], "delete": ["trash"], "remove": ["trash"], "close": ["cross"],
    "x": ["cross"], "copy": ["copy"], "back copy": ["back"], "paste": ["paste"], "cut": ["cut"], "find2": ["search"],
    "search": ["search"], "filter": ["filter"], "editor": ["edit"], "edit": ["edit"], "start": ["play"], "process": ["play"],
    "apply": ["check"], "list": ["list"], "hwtausch": ["swap", "orange"], "warn": ["warn", "orange"]
  };
  // The trees' icons say something about the entry: folder / text, with _error, _warning, _mixed (actual and target
  // differ), _sv (from the vehicle), _hwtausch (hardware differs), _dummy. The same as a colour and a dot.
  function treeIcon(name) {
    var m = /^(folder|text)(_.*)?$/.exec(name) || /^(?:(error)_(closed_folder|open_folder|leaf)|correct_(leaf))$/.exec(name);
    if (!m) return null;
    var has = function (w) { return name.indexOf(w) >= 0; };
    var glyph = has("folder") ? "folder" : name === "correct_leaf" ? "check" : name === "error_leaf" ? "warn" : "doctext";
    var col = has("error") ? C.red : has("warning") ? C.orange : has("mixed") ? C.blue : has("_sv") ? C.blue : has("correct") ? C.green
            : has("dummy") || has("noteditable") ? C.dim : null;
    return { glyph: glyph, color: col, second: has("mixed") && !has("error") && !has("warning") ? C.red : null,
             badge: has("hwtausch") ? C.green : null };
  }
  function replacement(ic, size) {
    if (!(ic instanceof Sw.ImageIcon)) return null;
    var d = String(ic.getDescription() || ""), m = /\/(?:esg|esys\/gui)\/(?:icons|images)\/([^\/]+)\.(?:gif|png)$/i.exec(d);
    if (!m) return size && d === "OpenLauncher: question" ? icon("help", size, 20, null) : null;
    var tr = treeIcon(m[1].toLowerCase());
    if (tr) return tr.glyph === "folder" || tr.glyph === "doctext" ? paper(tr.glyph, tr.color, tr.second, tr.badge)
                                                                   : icon(tr.glyph, 16, 15, tr.color, tr.badge);
    var f = FILES[m[1].toLowerCase().replace(/\d\d$/, "")] || FILES[m[1].toLowerCase()];
    if (!f || !G[f[0]]) return null;
    var box = size || Math.max(ic.getIconWidth(), ic.getIconHeight());
    if (!(box > 0)) return null;
    return icon(f[0], box, box > 20 ? 20 : Math.min(box, 15), f[1] ? C[f[1]] : null);
  }

  // ------------------------------------------------------------------ 2. the sidebar
  var MODULES = {
    TALCalculating: "calc", FSCComfortViewer: "key", CertificateManagementComfort: "cert", SFAComfort: "shield", KDSComfort: "lock",
    Anflash: "bolt", TALProcessing: "play", VehicleConfigurationManagement: "car", Coding: "code", CodingVerifikation: "check",
    NCDPreparationExpert: "docplus", FSCExpertViewer: "key", "Tranportschluessel-Update": "truck", HDDUpdate: "map", OBDCVN: "pulse",
    CertificateManagementExpert: "cert", CertificateManagement: "cert", SFAExpert: "shield", KDSExpert: "lock", FAFPEditor: "car", TALEditor: "list",
    TALFilterEditor: "filter", SVTEditor: "tree", SWESEQEditor: "layers", FSCViewer: "key", FDLEditor: "sliders",
    AnflashEditor: "bolt", CAFViewer: "chip", LogViewer: "doctext", TalStatusViewer: "doccheck", "ODX-Charger": "load",
    Logisticdatamanagement: "folder", "SWE-Explorer": "box", ExternalApplication: "app",
    "Compare NCD": "compare", "Cache Labels": "disk", "FA Helper": "car", "DTC": "warn"
  };
  // What a module is for: coding, programming, the car itself, rights and certificates. The rest (files, logs) is steel.
  var USE = {};
  [[T.cobalt, "Coding CodingVerifikation NCDPreparationExpert FDLEditor CAFViewer Compare_NCD Cache_Labels"],
   [T.violet, "TALCalculating TALProcessing Anflash AnflashEditor Tranportschluessel-Update HDDUpdate TALEditor TALFilterEditor SVTEditor SWESEQEditor TalStatusViewer ODX-Charger SWE-Explorer"],
   [T.teal, "VehicleConfigurationManagement OBDCVN FAFPEditor FA_Helper DTC"],
   [T.brass, "FSCComfortViewer FSCExpertViewer FSCViewer CertificateManagementComfort CertificateManagementExpert CertificateManagement SFAComfort SFAExpert KDSComfort KDSExpert"]
  ].forEach(function (u) { u[1].split(" ").forEach(function (m) { USE[m.replace("_", " ")] = u[0]; }); });
  function moduleOf(r, map) { return map[String(r.button.getName() || r.label)] || map[r.label]; }
  var ROW = 28, HEAD = 34, PAD = 10, FAV = "Favorites";
  function drawStar(g, x, y, filled, hot) {
    if (filled) {
      var s = new Awt.geom.Path2D.Double(), k = 16 / 24;
      for (var i = 1; i < STAR.length; i += 2) s[i === 1 ? "moveTo" : "lineTo"](x + STAR[i] * k, y + STAR[i + 1] * k);
      s.closePath(); g.setColor(C.accent); g.fill(s);
    }
    draw(g, "star", x, y, 16, filled || hot ? C.accent : C.dim);
  }

  function priv(o, name) {
    for (var k = o.getClass(); k; k = k.getSuperclass()) {
      try { var f = k.getDeclaredField(name); f.setAccessible(true); return f.get(o); } catch (e) {}
    }
    throw "no field " + name;
  }
  function call(o, name) { var m = o.getClass().getDeclaredMethod(name); m.setAccessible(true); return m.invoke(o); }

  function stateFile(name) {
    var dir = java.lang.System.getProperty("ocm.state");
    return dir ? new java.io.File(String(dir), name) : null;
  }
  // What the user chose, one name per line: sidebar.txt the folded sections, favorites.txt the favorite modules
  function readNames(file) {
    var out = {};
    try {
      var f = stateFile(file);
      if (f && f.exists()) for each (var l in java.nio.file.Files.readAllLines(f.toPath())) if (String(l)) out[String(l)] = true;
    } catch (e) {}
    return out;
  }
  function saveNames(file, names) {
    try {
      java.nio.file.Files.write(stateFile(file).toPath(), new java.lang.String(Object.keys(names).join("\n")).getBytes("UTF-8"));
    } catch (e) { note("macOS: couldn't save " + file + ": " + e); }
  }

  // The sections and modules as E-Sys has them now (its own buttons, in its own order).
  function readSections(bar) {
    var out = [], bars = priv(bar, "bars");
    for each (var name in bars.keySet()) {
      var sec = { name: String(name), items: [] }, last = null;
      (function walk(c) {
        if (c instanceof Sw.AbstractButton && c.getIcon()) last = c;
        else if (c instanceof Sw.JLabel && last && c.getText()) { sec.items.push({ text: String(c.getText()), button: last }); last = null; }
        else if (c instanceof Awt.Container) { var k = c.getComponents(); for (var i = 0; i < k.length; i++) walk(k[i]); }
      })(call(bars.get(name), "getComponent"));
      if (sec.items.length) out.push(sec);
    }
    return out;
  }
  // E-Sys (and esys/tools.js) marks the open module's button with a bevelled border; all others have an empty one
  function marked(b) { return b.getBorder() instanceof Sw.border.CompoundBorder; }

  function sidebar(bar) {
    var closed = readNames("sidebar.txt"), favs = readNames("favorites.txt"), sections = [], rows = [], hover = -1, onStar = false, sig = "", shown = null;
    var font = UIM.getFont("Label.font"), small = font.deriveFont(Awt.Font.BOLD, font.getSize2D() - 1.5);

    var List = Java.extend(Sw.JComponent, Sw.Scrollable);
    var list = new List({
      paintComponent: function (g0) {
        var g = g0.create();
        try {
          g.setRenderingHint(Awt.RenderingHints.KEY_ANTIALIASING, Awt.RenderingHints.VALUE_ANTIALIAS_ON);
          var hints = Awt.Toolkit.getDefaultToolkit().getDesktopProperty("awt.font.desktophints");
          if (hints) g.addRenderingHints(hints);
          var w = list.getWidth(), clip = g.getClipBounds();
          g.setColor(C.side); g.fillRect(0, 0, w, list.getHeight());
          rows.forEach(function (r, i) {
            if (clip && (r.y + r.h < clip.y || r.y > clip.y + clip.height)) return;
            if (r.head) {
              g.setFont(small); g.setColor(C.dim);
              g["drawString(String,float,float)"](r.text, PAD + 8, r.y + r.h - 9);
              if (hover === i || closed[r.text]) draw(g, closed[r.text] ? "forward" : "down", w - PAD - 20, r.y + r.h - 20, 12, C.dim);
              return;
            }
            var on = marked(r.button), able = r.button.isEnabled();
            if (on || (hover === i && able)) { g.setColor(on ? C.select : C.hover); g.fill(new Round(PAD, r.y, w - 2 * PAD, r.h, 12, 12)); }
            var col = able ? moduleOf(r, USE) || T.steel : new Color(C.dim.getRed(), C.dim.getGreen(), C.dim.getBlue(), 120);
            draw(g, moduleOf(r, MODULES) || "app", PAD + 8, r.y + 6, 16, col, on ? 130 : 80);
            var star = hover === i;                       // the star to add or remove a favorite, under the mouse
            if (star) drawStar(g, w - PAD - 25, r.y + 6, !!favs[key(r)], onStar);
            g.setFont(font); g.setColor(able ? C.text : col);
            var fm = g.getFontMetrics();
            g["drawString(String,float,float)"](Sw.SwingUtilities.layoutCompoundLabel(fm, r.label, null, 0, 2, 0, 2, new Awt.Rectangle(0, 0, w - 2 * PAD - (star ? 62 : 38), r.h),
                         new Awt.Rectangle(), new Awt.Rectangle(), 0), PAD + 32, Math.floor(r.y + (r.h + fm.getAscent() - fm.getDescent()) / 2));
          });
        } finally { g.dispose(); }
      },
      getToolTipText: function (e) { var r = rows[at(e)]; return r && !r.head && starAt(e, r) ? starText(r) : r && !r.head ? (r.button.getToolTipText() || r.label) : null; },
      getPreferredScrollableViewportSize: function () { return list.getPreferredSize(); },
      getScrollableUnitIncrement: function () { return ROW; },
      getScrollableBlockIncrement: function (v) { return v.height - ROW; },
      getScrollableTracksViewportWidth: function () { return true; },
      getScrollableTracksViewportHeight: function () { var p = list.getParent(); return !!p && p.getHeight() > list.getPreferredSize().height; }
    });
    list.setOpaque(true);
    Sw.ToolTipManager.sharedInstance().registerComponent(list);

    function at(e) { var y = e.getY(); for (var i = 0; i < rows.length; i++) if (y >= rows[i].y && y < rows[i].y + rows[i].h) return i; return -1; }
    // Favorites: modules with a star, in a section at the top as long as there are any. They stay in their own section too.
    function key(m) { return String(m.button.getName() || m.text || m.label); }
    function favorites() {
      var by = {};
      sections.forEach(function (s) { s.items.forEach(function (m) { if (!by[key(m)]) by[key(m)] = m; }); });
      return Object.keys(favs).filter(function (k) { return by[k]; }).map(function (k) { return by[k]; });
    }
    function starAt(e, r) { return r && !r.head && e.getX() >= list.getWidth() - PAD - 32 && e.getX() < list.getWidth() - PAD; }
    function starText(r) { return favs[key(r)] ? "Remove from Favorites" : "Add to Favorites"; }
    function toggle(r) {
      var before = favorites().length && !closed[FAV] ? favorites().length : 0, had = favorites().length > 0;
      if (favs[key(r)]) delete favs[key(r)]; else favs[key(r)] = true;
      saveNames("favorites.txt", favs);
      layout();
      // the list below doesn't move under the mouse while you add or remove
      var n = favorites().length, shift = ((n && !closed[FAV] ? n : 0) - before) * ROW + ((n > 0) - had) * HEAD, v = list.getVisibleRect();
      if (v.y > 0 && shift) Sw.SwingUtilities.invokeLater(function () { list.scrollRectToVisible(new Awt.Rectangle(0, Math.max(0, v.y + shift), 1, v.height)); });
    }
    function layout() {
      var y = 4, fav = favorites();
      rows = [];
      (fav.length ? [{ name: FAV, items: fav }] : []).concat(sections).forEach(function (s) {
        rows.push({ head: true, text: s.name, y: y, h: HEAD }); y += HEAD;
        if (!closed[s.name]) s.items.forEach(function (m) { rows.push({ label: m.text, button: m.button, y: y, h: ROW }); y += ROW; });
      });
      list.setPreferredSize(new Awt.Dimension(200, y + 12));
      list.revalidate(); list.repaint();
    }
    var changed = new java.beans.PropertyChangeListener({ propertyChange: function (e) {
      var p = String(e.getPropertyName());
      if (p === "border" || p === "enabled") { list.repaint(); if (p === "border") Sw.SwingUtilities.invokeLater(reveal); }
    } });
    function reveal() {              // the open module is always in view, also when E-Sys opened it itself
      for (var i = 0; i < rows.length; i++) {
        if (rows[i].head || !marked(rows[i].button) || shown === rows[i].button) continue;
        shown = rows[i].button;
        list.scrollRectToVisible(new Awt.Rectangle(0, rows[i].y - ROW, 1, 3 * ROW));
        return;
      }
    }
    function update() {              // E-Sys adds and removes modules (Personal view, OpenLauncher's own section)
      var now = readSections(bar);
      var s = now.map(function (x) { return x.name + ":" + x.items.map(function (m) { return m.text + "@" + java.lang.System.identityHashCode(m.button); }).join(","); }).join("|");
      if (s === sig) return;
      sig = s; sections = now;
      now.forEach(function (x) { x.items.forEach(function (m) {
        if (m.button.getClientProperty("ocm.row")) return;
        m.button.putClientProperty("ocm.row", true);
        m.button.addPropertyChangeListener(changed);
      }); });
      layout(); reveal();
    }

    var Mouse = Java.extend(Awt.event.MouseAdapter);
    var mouse = new Mouse({
      mouseMoved: function (e) {
        var i = at(e), s = !!starAt(e, rows[i]);
        if (i !== hover || s !== onStar) { hover = i; onStar = s; list.repaint(); }
      },
      mouseExited: function () { hover = -1; list.repaint(); },
      mousePressed: function (e) {
        var r = rows[at(e)];
        if (!r) return;
        if (e.isPopupTrigger() || e.getButton() === 3) {
          if (r.head) return;
          var menu = new Sw.JPopupMenu(), it = new Sw.JMenuItem(starText(r));
          it.addActionListener(function () { toggle(r); });
          menu.add(it); menu.show(list, e.getX(), e.getY());
          return;
        }
        if (e.getButton() !== 1) return;
        if (starAt(e, r)) { toggle(r); return; }
        if (r.head) {
          if (closed[r.text]) delete closed[r.text]; else closed[r.text] = true;
          saveNames("sidebar.txt", closed); layout();
        } else if (r.button.isEnabled()) { shown = r.button; r.button.doClick(0); }
      }
    });
    list.addMouseListener(mouse); list.addMouseMotionListener(mouse);

    var sp = new Sw.JScrollPane(list, 20, 31);
    sp.setBorder(BF.createEmptyBorder());   // 20, 31: vertical as needed, horizontal never
    sp.getViewport().setBackground(C.side);
    sp.getVerticalScrollBar().putClientProperty("FlatLaf.style", { track: C.side, hoverTrackColor: C.side });
    update();
    return { panel: sp, update: update };
  }

  var bars = [];                     // the sidebars, to keep up to date
  function installSidebar(view) {
    if (view.getClientProperty("ocm.sidebar") !== null) return;
    view.putClientProperty("ocm.sidebar", false);          // tried once
    var bar = priv(view, "outlook"), side = sidebar(bar);
    var own = view.getComponents();
    for (var i = 0; i < own.length; i++) { view.remove(own[i]); own[i].setVisible(false); view.add(own[i], Awt.BorderLayout.SOUTH); }
    view.add(side.panel, Awt.BorderLayout.CENTER);
    view.setMaximumSize(new Awt.Dimension(360, 100000));
    view.setPreferredSize(new Awt.Dimension(248, 600));
    // E-Sys's frames around the bar go; the split next to it becomes a hairline
    for (var p = view, child = view; p; child = p, p = p.getParent()) {
      if (p instanceof Sw.JSplitPane) {
        p.setDividerSize(1);
        p.getUI().getDivider().setBorder(BF.createMatteBorder(0, 1, 0, 0, C.hairline));
        p.setDividerLocation(248);
        break;
      }
      if (p instanceof Sw.JComponent) { p.setBorder(BF.createEmptyBorder()); p.setBackground(C.side); p.putClientProperty("ocm.skip", true); }
    }
    view.putClientProperty("ocm.sidebar", true);
    bars.push(side);
    view.revalidate(); view.repaint();
    note("macOS: sidebar in place");
  }

  // ------------------------------------------------------------------ 3. the clean-up
  function grey(c) { return Math.abs(c.getRed() - c.getGreen()) < 14 && Math.abs(c.getGreen() - c.getBlue()) < 14; }
  function light(c) { return (c.getRed() * 3 + c.getGreen() * 6 + c.getBlue()) / 10; }
  function own(c) { return c && !(c instanceof UIResource); }

  function betterFg(c) {             // E-Sys's fixed text colours, readable on the theme's background; null: leave it
    if (!own(c)) return null;
    if (grey(c)) return dark && light(c) < 110 ? C.text : null;
    if (c.equals(Color.BLUE)) return C.blue;
    if (c.equals(Color.RED)) return C.red;
    if (dark && light(c) < 70) return c.getBlue() > c.getRed() ? C.blue : c.getRed() > c.getGreen() ? C.red : C.green;
    return null;
  }
  function betterBorder(b) {         // undefined: leave it
    if (!b || b instanceof UIResource) return undefined;
    var n = String(b.getClass().getSimpleName());
    if (b instanceof Sw.border.TitledBorder) {
      b.setBorder(new Line(new Awt.Insets(5, 5, 5, 5), C.hairline, 1, 10));
      b.setTitleFont(UIM.getFont("Label.font").deriveFont(Awt.Font.BOLD));
      b.setTitleColor(C.dim);
      return b;
    }
    if (n === "CustomLineBorder" || n === "UnderLineBorder") return BF.createEmptyBorder(1, 1, 1, 1);   // around every view
    if (b instanceof Sw.border.EtchedBorder) return new Line(new Awt.Insets(1, 1, 1, 1), C.hairline, 1, 0);
    if (b instanceof Sw.border.BevelBorder) return BF.createEmptyBorder(1, 1, 1, 1);
    if (b instanceof Sw.border.LineBorder && b.getLineColor && grey(b.getLineColor())) return BF.createLineBorder(C.hairline);
    if (b instanceof Sw.border.CompoundBorder) {
      var o = betterBorder(b.getOutsideBorder()), i = betterBorder(b.getInsideBorder());
      if (o === undefined && i === undefined) return undefined;
      return BF.createCompoundBorder(o === undefined ? b.getOutsideBorder() : o, i === undefined ? b.getInsideBorder() : i);
    }
    return undefined;
  }

  function fixBorder(c) {
    var b;
    try { b = c.getBorder(); } catch (e) { return; }
    if (!b || c.getClientProperty("ocm.border") === b) return;
    var n = betterBorder(b);
    c.putClientProperty("ocm.border", n === undefined ? b : n);
    if (n !== undefined) { if (n === b) c.repaint(); else c.setBorder(n); }
  }
  function fixColors(c) {
    var fg = c.isForegroundSet() ? betterFg(c.getForeground()) : null;
    if (fg) c.setForeground(fg);
    var bg = c.isBackgroundSet() ? c.getBackground() : null;
    if (c instanceof Sw.text.JTextComponent) {
      // white, or the grey E-Sys gives a field that can't be typed in; a warning colour (red, yellow) stays
      if (own(bg) && grey(bg) && light(bg) > 200) c.setBackground(UIM.getColor(c.isEditable() ? "TextField.background" : "TextField.inactiveBackground"));
    } else if (c instanceof Sw.JButton) {
      if (own(bg) && grey(bg) && light(bg) > 200) c.setBackground(UIM.getColor("Button.background"));
    } else if (dark && own(bg) && grey(bg) && light(bg) > 150) {
      var k = c instanceof Sw.JTree ? "Tree.background" : c instanceof Sw.JTable ? "Table.background" : c instanceof Sw.JList ? "List.background" : null;
      c.setBackground(k ? UIM.getColor(k) : null);
    }
  }
  // a frame around a list or a text is useful; around a whole view it only adds a second line
  function fixScroll(sp) {
    if (own(sp.getViewportBorder())) sp.setViewportBorder(null);
    var v = sp.getViewport() ? sp.getViewport().getView() : null;
    if (!v || v instanceof Sw.JTree || v instanceof Sw.JTable || v instanceof Sw.JList || v instanceof Sw.text.JTextComponent) return;
    sp.setBorder(BF.createEmptyBorder());
  }
  function fixIcon(c) {
    var ic = c.getIcon(), r = replacement(ic), a = !r && c.getAction && ic instanceof Sw.ImageIcon && !ic.getDescription() ? c.getAction() : null;
    // the toolbar of 22.10 and newer: a scaled (and inverted) copy of the icon that belongs to what the button does
    if (a) r = replacement(a.getValue("SmallIcon") || a.getValue("LargeIcon"), ic.getIconWidth());
    if (r) c.setIcon(r);
  }
  // E-Sys gives buttons and labels a width measured on Windows; when the text needs more here, it gets it
  function fixWidth(c) {
    if (!(c instanceof Sw.JButton || c instanceof Sw.JLabel) || !c.isPreferredSizeSet() || !c.getText() || !c.getUI()) return;
    if (/^(<html|\s*$|\.\.\.)/i.test(String(c.getText()))) return;
    var has = c.getPreferredSize(), need = c.getUI().getPreferredSize(c).width;
    if (need <= has.width || need > has.width + 120) return;
    c.setPreferredSize(new Awt.Dimension(need, has.height));
    if (c.isMinimumSizeSet()) c.setMinimumSize(new Awt.Dimension(need, c.getMinimumSize().height));
    if (c.isMaximumSizeSet() && c.getMaximumSize().width < need) c.setMaximumSize(new Awt.Dimension(need, c.getMaximumSize().height));
    c.revalidate();
  }
  // ... and a panel that may not grow the few lines its fields are higher here (Options > System data)
  function fixHeight(c) {
    if (!(c instanceof Sw.JPanel) || !c.isMaximumSizeSet() || !c.getLayout()) return;
    // E-Sys builds its window outside Swing's thread: Swing's own order, first the lock on the window, then the layout's
    var max = c.getMaximumSize(), need = Java.synchronized(function () { return c.getLayout().preferredLayoutSize(c).height; }, c.getTreeLock())();
    if (need <= max.height || need > max.height + 60) return;
    c.setMaximumSize(new Awt.Dimension(max.width, need));
    if (c.isPreferredSizeSet()) c.setPreferredSize(new Awt.Dimension(c.getPreferredSize().width, need));
    c.revalidate();
  }
  // A fixed side panel (Coding, TAL-Calculating, ...) as wide as what's in it, so nothing is cut off on the right
  function fixSide(split) {
    var l = split.getLayout(), side = l instanceof Awt.BorderLayout ? l.getLayoutComponent(Awt.BorderLayout.EAST) : null, sp = null;
    if (!side || split.getWidth() < 100) return;
    (function find(c) {
      if (sp) return;
      if (c instanceof Sw.JScrollPane) { sp = c; return; }
      if (c instanceof Awt.Container) { var k = c.getComponents(); for (var i = 0; i < k.length; i++) find(k[i]); }
    })(side);
    var view = sp && sp.getViewport().getView();
    if (!view || view instanceof Sw.JTree || view instanceof Sw.JTable || view instanceof Sw.JList) return;
    var frame = side.getWidth() - sp.getWidth();
    var need = Math.min(view.getPreferredSize().width + (frame > 0 ? frame : 8) + 14, Math.round(split.getWidth() * 0.62));
    if (Math.abs(need - side.getPreferredSize().width) < 2) return;
    side.setPreferredSize(new Awt.Dimension(need, side.getPreferredSize().height));
    split.revalidate();
  }
  // The strip between two parts of a window that can be dragged: a bar with a grip in the middle, blue under the pointer.
  // E-Sys draws nothing there, so only the pointer changing showed that it can be moved.
  var BAR = 9, bar = { fill: rgb(0x3A3A3F, 0xDEDEE3), over: rgb(0x46464C, 0xD0D0D7), grip: rgb(0xA6A6AD, 0x7C7C84), held: null };
  var barBorder = new (Java.extend(Sw.border.AbstractBorder))({
    paintBorder: function (d, g0, x, y, w, hh) {
      var split = d.getParent(), g = g0.create();
      try {
        var tall = split.getOrientation() === Sw.JSplitPane.HORIZONTAL_SPLIT, on = split.isEnabled(), over = on && (bar.held ? bar.held === d : d.isMouseOver());
        g.setRenderingHint(Awt.RenderingHints.KEY_ANTIALIASING, Awt.RenderingHints.VALUE_ANTIALIAS_ON);
        g.setColor(over ? bar.over : bar.fill);
        g.fillRect(x, y, w, hh);
        if (!on) return;                                    // can't be moved: no grip
        var len = Math.min(44, (tall ? hh : w) / 3), th = 3;
        g.setColor(over ? C.accent : bar.grip);
        g.fill(tall ? new Round(x + (w - th) / 2, y + (hh - len) / 2, th, len, th, th) : new Round(x + (w - len) / 2, y + (hh - th) / 2, len, th, th, th));
      } finally { g.dispose(); }
    }
  });
  var barMouse = new (Java.extend(Awt.event.MouseAdapter))({
    mouseEntered: function (e) { e.getComponent().repaint(); },
    mouseExited: function (e) { e.getComponent().repaint(); },
    mousePressed: function (e) { bar.held = e.getComponent(); e.getComponent().repaint(); },
    mouseReleased: function (e) { bar.held = null; e.getComponent().repaint(); }
  });
  function fixDivider(split) {
    var ui = split.getUI(), d = ui.getDivider ? ui.getDivider() : null;
    if (!d || split.getDividerSize() < 2) return;           // the line next to the sidebar, and a folded pane
    if (split.getDividerSize() !== BAR) split.setDividerSize(BAR);
    if (d.getBorder() === barBorder) return;
    d.setBorder(barBorder);
    d.addMouseListener(barMouse);
  }
  function fixText(c) {              // fixed dark greys inside HTML labels (the status bar)
    var t = c.getText();
    if (dark && t && /<font color="#4C4646">/i.test(String(t))) c.setText(String(t).replace(/<font color="#4C4646">/ig, '<font color="#98989D">'));
  }

  // E-Sys changes colours, borders and icons while it runs: the same fixes again, right when it does
  var busy = false;
  var watch = new java.beans.PropertyChangeListener({ propertyChange: function (e) {
    if (busy) return;
    var p = String(e.getPropertyName()), c = e.getSource();
    busy = true;
    try {
      if (p === "icon") { if (c.getIcon) fixIcon(c); }
      else if (p === "border") fixBorder(c);
      else if (p === "background" || p === "foreground") fixColors(c);
      else if (p === "text") { if (c instanceof Sw.JLabel) fixText(c); fixWidth(c); }
    } catch (x) {} finally { busy = false; }
  } });

  function isA(c, name) { return String(c.getClass().getName()) === name; }

  function special(c) {              // the window's own bars, once
    if (E.isBar(c, "tool")) {
      c.setBorder(BF.createCompoundBorder(BF.createMatteBorder(0, 0, 1, 0, C.hairline), BF.createEmptyBorder(3, 8, 3, 8)));
      c.putClientProperty("ocm.border", c.getBorder());
      c.setPreferredSize(new Awt.Dimension(100, 42));
    } else if (E.isBar(c, "status")) {
      c.setBorder(BF.createCompoundBorder(BF.createMatteBorder(1, 0, 0, 0, C.hairline), BF.createEmptyBorder(1, 8, 1, 8)));
      c.putClientProperty("ocm.border", c.getBorder());
      c.setPreferredSize(new Awt.Dimension(100, 30));
      var in0 = c.getComponent(0);
      in0.setPreferredSize(new Awt.Dimension(1100, 27));
      in0.setLayout(new Awt.FlowLayout(Awt.FlowLayout.RIGHT, 4, 2));
      var kids = in0.getComponents();
      for (var i = 0; i < kids.length; i++) if (kids[i] instanceof Sw.JButton) kids[i].setPreferredSize(new Awt.Dimension(84, 22));
    } else if (isA(c, "com.bmw.esys.gui.outlookbar.OutlookView")) {
      try { installSidebar(c); } catch (e) { note("macOS: sidebar not active, E-Sys's own is used: " + e); }
    }
  }

  // Rows of lists, tables and trees. E-Sys's renderers set fixed colours for every row (light grey for every other one,
  // black, blue or red text), which can't be read on a dark window. The pane Swing paints rows through corrects them
  // just for the painting; E-Sys keeps its own renderers and their colours.
  function rowBg(c) {
    if (!own(c) || c.getAlpha() < 40 || light(c) < 120) return null;
    if (grey(c)) return !dark && light(c) < 200 ? null : light(c) > 250 ? C.row : C.stripe;
    function mix(v, w) { return Math.round(v * 0.32 + w * 0.68) | 0; }      // a coloured row stays recognisable, but dark
    return new Color(mix(c.getRed(), 0x28), mix(c.getGreen(), 0x28), mix(c.getBlue(), 0x28));
  }
  var RowPane = Java.extend(Sw.CellRendererPane);
  function painted(c, undo) {
    if (c instanceof Sw.JComponent) {
      var bg = c.isBackgroundSet() ? c.getBackground() : null, fg = c.isForegroundSet() ? c.getForeground() : null;
      var nb = bg ? rowBg(bg) : null, nf = fg ? betterFg(fg) : null;
      if (nb) { c.setBackground(nb); undo.push(function () { c.setBackground(bg); }); }
      if (nf) { c.setForeground(nf); undo.push(function () { c.setForeground(fg); }); }
      var ic = c.getIcon ? c.getIcon() : null, r = ic ? rowIcon(ic) : null;
      if (r) { c.setIcon(r); undo.push(function () { c.setIcon(ic); }); }
    }
    var k = c.getComponents ? c.getComponents() : [];
    for (var i = 0; i < k.length; i++) painted(k[i], undo);
  }
  var rowIcons = new java.util.IdentityHashMap();
  function rowIcon(ic) {
    if (!rowIcons.containsKey(ic)) rowIcons.put(ic, replacement(ic));
    return rowIcons.get(ic);
  }
  var U = (function () { var f = Java.type("sun.misc.Unsafe").class.getDeclaredField("theUnsafe"); f.setAccessible(true); return f.get(null); })();
  var UIS = [[Sw.JList, Java.type("javax.swing.plaf.basic.BasicListUI")], [Sw.JTable, Java.type("javax.swing.plaf.basic.BasicTableUI")],
             [Sw.JTree, Java.type("javax.swing.plaf.basic.BasicTreeUI")]];
  function fixRows(c) {
    for (var i = 0; i < UIS.length; i++) {
      if (!(c instanceof UIS[i][0]) || !(c.getUI() instanceof UIS[i][1])) continue;
      var f = UIS[i][1].class.getDeclaredField("rendererPane"), at = U.objectFieldOffset(f);   // Java keeps it closed to scripts
      var old = U.getObject(c.getUI(), at);
      if (!old) return;
      var pane = new RowPane() {
        paintComponent: function (g, comp, parent, x, y, w, hh, validate) {
          if (arguments.length !== 8 || !comp) { return arguments.length === 8 ? Java.super(pane).paintComponent(g, comp, parent, x, y, w, hh, validate) : undefined; }
          var undo = [];
          try { painted(comp, undo); } catch (e) {}
          try { Java.super(pane).paintComponent(g, comp, parent, x, y, w, hh, validate); }
          finally { for (var j = undo.length - 1; j >= 0; j--) undo[j](); }
        }
      };
      U.putObject(c.getUI(), at, pane);
      c.remove(old);
      c.add(pane);
      return;
    }
  }

  // The modules E-Sys builds with JavaFX, inside a JFXPanel: a stylesheet on their scene
  function css(c) { return "#" + java.lang.Integer.toHexString(c.getRGB()).substring(2); }
  var fxStyle = null, FxPanel = null;
  try { FxPanel = Java.type("javafx.embed.swing.JFXPanel"); } catch (e) {}      // a Java without JavaFX
  function fixFx(panel) {
    var scene = panel.getScene();
    if (!scene) {                    // E-Sys fills it in a moment later: look again right away, so it's never white
      var n = Number(panel.getClientProperty("ocm.fxTry") || 0);
      panel.putClientProperty("ocm.fxTry", n + 1);
      if (n < 100) { var again = new Sw.Timer(30, function () { fixFx(panel); }); again.setRepeats(false); again.start(); }
      return;
    }
    if (panel.getClientProperty("ocm.fx") === scene) return;
    panel.putClientProperty("ocm.fx", scene);
    if (!fxStyle) fxStyle = "-ol-window: " + css(UIM.getColor("Panel.background")) + "; -ol-control: " + css(UIM.getColor("Button.background")) +
        "; -ol-field: " + css(UIM.getColor("TextArea.background")) + "; -ol-hover: " + css(rgb(0x6A6A6E, 0xD0D0D4)) + "; -ol-line: " + css(C.hairline) +
        "; -ol-text: " + css(C.text) + "; -ol-dim: " + css(C.dim) + "; -ol-accent: " + css(C.accent) +
        "; -ol-bar: " + css(bar.fill) + "; -ol-bar-over: " + css(bar.over) + "; -ol-grip: " + css(bar.grip) + ";";
    Java.type("javafx.application.Platform").runLater(function () {
      try {
        scene.getStylesheets().add(new java.io.File(h.dir, "look-fx.css").toURI().toString());
        var root = scene.getRoot();
        root.setStyle((root.getStyle() ? root.getStyle() + ";" : "") + fxStyle);
      } catch (e) { note("macOS: JavaFX module keeps its own look: " + e); }
    });
  }

  function visit(c) {
    if (c instanceof Sw.JComponent && c.getClientProperty("ocm.look") === null) {
      c.putClientProperty("ocm.look", true);
      special(c);
      if (c.getClientProperty("ocm.skip") === null) {
        fixBorder(c); fixColors(c);
        if (c.getIcon) fixIcon(c);
        if (c instanceof Sw.JLabel) fixText(c);
        fixWidth(c); fixHeight(c);
        if (c instanceof Sw.JScrollPane) fixScroll(c);
        try { fixRows(c); } catch (e) { if (!fixRows.failed) { fixRows.failed = true; note("macOS: row colours: " + e); } }
        c.addPropertyChangeListener(watch);
      }
    }
    if (isA(c, "com.bmw.esys.gui.AbstractView$FixedSplitPane")) fixSide(c);
    if (c instanceof Sw.JSplitPane) fixDivider(c);
    if (FxPanel && c instanceof FxPanel) { fixFx(c); return; }
    if (c instanceof Sw.JComponent && c.getClientProperty("ocm.sidebar") !== null) return;   // ours, and E-Sys's hidden bar
    if (c instanceof Awt.Container) { var k = c.getComponents(); for (var i = 0; i < k.length; i++) visit(k[i]); }
  }

  function windows(f) {
    var w = Awt.Window.getWindows();
    for (var i = 0; i < w.length; i++) if (w[i] instanceof Sw.JFrame || w[i] instanceof Sw.JDialog) f(w[i]);
  }
  function pass() {
    busy = true;
    try {
      windows(function (w) {
        var r = w.getRootPane();
        if (!r) return;
        if (r.getClientProperty("ocm.look") === null) {     // the title bar in the window's own colour
          r.putClientProperty("apple.awt.transparentTitleBar", true);
        }
        visit(r);
      });
      bars.forEach(function (b) { b.update(); });
    } catch (e) { if (!pass.failed) { pass.failed = true; note("macOS: modern look, clean-up: " + e); } } finally { busy = false; }
  }

  // right after E-Sys adds something to a window (a module opening), and every 1.5 s for what that misses
  var queued = false;
  function soon() {
    if (queued) return;
    queued = true;
    Sw.SwingUtilities.invokeLater(function () { queued = false; pass(); });
  }
  Awt.Toolkit.getDefaultToolkit().addAWTEventListener(new Awt.event.AWTEventListener({
    eventDispatched: function (e) { if (e.getID() === Awt.event.ContainerEvent.COMPONENT_ADDED && !(e.getSource() instanceof Sw.CellRendererPane)) soon(); }
  }), Awt.AWTEvent.CONTAINER_EVENT_MASK);
  var t = new Sw.Timer(1500, function () { pass(); });
  t.setInitialDelay(300);
  t.start();
  return { icon: icon, colors: C };
});
