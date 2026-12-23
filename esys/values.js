// OpenLauncher: coding values in the FDL-Editor and CAF-Viewer, readable and easy to click. Loaded by macos.js.
//
// - A value shows its name first: "wert_02 nicht_aktiv [default]" becomes nicht_aktiv, with "default" in grey. A value
//   without a known name keeps wert_NN: never a guess. The full name is in the tooltip.
// - The value under "Ausgelesen" is a field as wide as the tree, with its code (Werte) on the right. Edit, or a
//   double-click, opens the list right away; Esc or a click next to it changes nothing.
// Only what's drawn changes. The tree's nodes and the list's items stay E-Sys's own: E-Sys finds the chosen value by
// its full name and writes it exactly as before.
(function (h) {
  var Sw = javax.swing, Awt = java.awt, UIM = Sw.UIManager;
  var TREE = "com.bmw.esys.gui.component.ValidatingTree";
  var CAF = /^com\.bmw\.esys\.gui\.(coding\.CAFView\$|caf\.CafView\$|caf\.view\.)CafTreeCellRenderer$/;   // until 3.36, until 25.10, 26
  var GAP = 20, EDGE = 10;            // icon + gap in front of the text; space kept on the right

  function parse(text) {              // { name, hint } or null
    var m = /^(\*?\s*)(wert_\d+)(?:\s+([^\[]*[^\[\s]))?\s*(?:\[(.*)\])?$/.exec(text);
    return m ? { name: m[1] + (m[3] || m[2]), hint: m[4] || "" } : null;
  }
  function prop(node) { try { return String(node.getUserObjectPropertyName()); } catch (e) { return ""; } }
  function isValue(node) {            // the value that's coded: the one you can change
    var p = node.getParent ? node.getParent() : null;
    return !!p && prop(node) === "ParamName" && prop(p).indexOf("Interpretation") === 0;
  }
  // all rows below one, also those the filter (Default Values, Parameter) hides
  function below(node) { return Java.from(java.util.Collections.list(node.children())); }
  function kind(node) {               // for the colour of its folder (esys/look.js)
    var p = prop(node);
    return p.indexOf("Datagroup") === 0 ? "group" : p.indexOf("Function[") === 0 ? "fn"
         : p === "Interpretation" || p === "ParamName" ? "read"
         : /^(CondParam|ActivatingCondition|BoolExpression|DefVal)/.test(p) ? "option" : null;
  }
  function codeOf(node) {             // from the "Werte=01" below a value, or next to the coded one
    var ks = below(node);
    for (var i = 0; i < ks.length; i++) {
      var c = ks[i];
      if (prop(c) === "Values") return String(c).replace(/^[^=]*=\s*/, "");
    }
    return "";
  }
  function codes(node) {              // full value name -> code, for the list
    var out = {}, fn = node.getParent().getParent(), ks = fn ? below(fn) : [];
    for (var i = 0; i < ks.length; i++) {
      var c = ks[i];
      if (prop(c).indexOf("CondParam") === 0) out[String(c)] = codeOf(c);
    }
    return out;
  }

  function mix(a, b, part) {
    var f = function (x, y) { return Math.round(x + (y - x) * part) | 0; };
    return new Awt.Color(f(a.getRed(), b.getRed()), f(a.getGreen(), b.getGreen()), f(a.getBlue(), b.getBlue()));
  }
  // name, hint in grey, code on the right
  function drawValue(g, c, v, x, right, onColor) {
    var hints = Awt.Toolkit.getDefaultToolkit().getDesktopProperty("awt.font.desktophints");
    if (hints) g.addRenderingHints(hints);
    var font = c.getFont(), fg = c.getForeground(), dim = mix(fg, c.getBackground(), onColor ? 0.15 : 0.42);
    g.setFont(font);
    var fm = g.getFontMetrics(), y = Math.floor((c.getHeight() + fm.getAscent() - fm.getDescent()) / 2);
    if (v.code) {
      right -= fm.stringWidth(v.code);
      g.setColor(dim); g["drawString(String,float,float)"](v.code, right, y);
      right -= 14;
    }
    g.setColor(fg);
    var name = fit(fm, v.name, right - x);
    g["drawString(String,float,float)"](name, x, y);
    x += fm.stringWidth(name) + 10;
    if (v.hint && right - x > 24) { g.setColor(dim); g["drawString(String,float,float)"](fit(fm, v.hint, right - x), x, y); }
  }
  function fit(fm, s, w) {
    if (fm.stringWidth(s) <= w) return s;
    while (s && fm.stringWidth(s + "…") > w) s = s.substring(0, s.length - 1);
    return s + "…";
  }

  // ------------------------------------------------------------------ in the tree
  function room(tree, node) {         // from the row's icon to the right edge
    var ui = tree.getUI(), step = ui.getLeftChildIndent ? ui.getLeftChildIndent() + ui.getRightChildIndent() : 20;
    var depth = node.getLevel() + (tree.isRootVisible() ? (tree.getShowsRootHandles() ? 1 : 0) : (tree.getShowsRootHandles() ? 0 : -1));
    var w = tree.getParent() instanceof Sw.JViewport ? tree.getParent().getWidth() : tree.getWidth();
    return Math.max(240, w - tree.getInsets().left - depth * step - EDGE);
  }
  function renderer(own) {
    var v = null, wide = 0;
    var cell = new (Java.extend(Sw.JLabel))({
      getPreferredSize: function () {
        if (!v) return new Awt.Dimension(0, 0);
        var fm = cell.getFontMetrics(cell.getFont());
        return new Awt.Dimension(wide || GAP + fm.stringWidth(v.name) + (v.hint ? 10 + fm.stringWidth(v.hint) : 0) + 6, Math.max(18, fm.getHeight() + 2));
      },
      paintComponent: function (g0) {
        var g = g0.create();
        try {
          var w = cell.getWidth(), hh = cell.getHeight(), ic = cell.getIcon();
          g.setRenderingHint(Awt.RenderingHints.KEY_ANTIALIASING, Awt.RenderingHints.VALUE_ANTIALIAS_ON);
          if (ic) ic.paintIcon(cell, g, 0, Math.floor((hh - ic.getIconHeight()) / 2));
          if (wide) {
            var fg = cell.getForeground();
            g.setColor(new Awt.Color(fg.getRed(), fg.getGreen(), fg.getBlue(), 20));
            g.fillRoundRect(GAP, 1, w - GAP, hh - 2, 8, 8);
            g.setColor(mix(fg, cell.getBackground(), 0.42));
            var x = w - 13, m = hh / 2;
            g.setStroke(new Awt.BasicStroke(1.3, 1, 1));
            g.drawPolyline(Java.to([x - 3, x, x + 3], "int[]"), Java.to([m - 2, m - 5, m - 2], "int[]"), 3);
            g.drawPolyline(Java.to([x - 3, x, x + 3], "int[]"), Java.to([m + 2, m + 5, m + 2], "int[]"), 3);
          }
          drawValue(g, cell, v, GAP + (wide ? 8 : 0), wide ? w - 26 : w + 40);
        } finally { g.dispose(); }
      }
    });
    return new (Java.extend(Sw.tree.TreeCellRenderer))({
      getTreeCellRendererComponent: function (tree, node, sel, open, leaf, row, focus) {
        var c = own.getTreeCellRendererComponent(tree, node, sel, open, leaf, row, focus);
        try {
          var what = kind(node);
          if (c instanceof Sw.JComponent) c.putClientProperty("ocm.kind", what);
          var text = String(node), field = leaf && isValue(node) && node.isEditable(), p = parse(text);
          if (!field && !(p && prop(node).indexOf("CondParam") === 0)) return c;
          v = p || { name: text, hint: "" };
          v.code = field ? codeOf(node.getParent()) : "";
          wide = field ? room(tree, node) : 0;
          cell.setFont(c.getFont() || tree.getFont());
          cell.setForeground(c.getForeground());
          cell.setBackground(tree.getBackground());
          cell.setIcon(c.getIcon());
          cell.putClientProperty("ocm.kind", what);
          cell.setToolTipText(text);
          cell.setEnabled(tree.isEnabled());
          return cell;
        } catch (e) { once(e); return c; }
      }
    });
  }
  var told = false;
  function once(e) { if (!told) { told = true; h.note("Coding values: " + e); } }

  // ------------------------------------------------------------------ while editing
  function comboCell(combo, map) {
    var v = { name: "", hint: "", code: "" }, on = false, chosen = false, inList = false;
    var cell = new (Java.extend(Sw.JLabel))({
      getPreferredSize: function () { return new Awt.Dimension(120, inList ? 26 : 18); },
      paintComponent: function (g0) {
        var g = g0.create();
        try {
          if (inList) { g.setColor(cell.getBackground()); g.fillRect(0, 0, cell.getWidth(), cell.getHeight()); }
          if (inList && on) { g.setFont(cell.getFont()); g.setColor(cell.getForeground()); g["drawString(String,float,float)"]("✓", 7, Math.floor(cell.getHeight() / 2) + 5); }
          drawValue(g, cell, v, inList ? 24 : 4, cell.getWidth() - (inList ? 12 : 6), chosen);
        } finally { g.dispose(); }
      }
    });
    return new (Java.extend(Sw.ListCellRenderer))({
      getListCellRendererComponent: function (list, item, index, sel, focus) {
        var text = String(item);
        inList = index >= 0; chosen = inList && sel;
        on = inList && item !== null && item.equals(combo.getSelectedItem());
        v = parse(text) || { name: text, hint: "" };
        v.code = map[text] || "";
        cell.setFont(list.getFont());
        cell.setForeground(sel && inList ? list.getSelectionForeground() : list.getForeground());
        cell.setBackground(sel && inList ? list.getSelectionBackground() : list.getBackground());
        return cell;
      }
    });
  }
  function editing(tree, panel) {
    var path = tree.getSelectionPath(), node = path ? path.getLastPathComponent() : null;
    var k = panel.getComponents(), field = k.length ? k[k.length - 1] : null, combo = field instanceof Sw.JComboBox;
    if (!node || !(combo || field instanceof Sw.JTextField)) return;
    var w = room(tree, node), hh = tree.getRowHeight() > 0 ? tree.getRowHeight() : 24;
    panel.setLayout(new (Java.extend(Awt.LayoutManager))({
      addLayoutComponent: function () {}, removeLayoutComponent: function () {},
      minimumLayoutSize: function () { return new Awt.Dimension(w, hh); },
      preferredLayoutSize: function () { return new Awt.Dimension(w, hh); },
      layoutContainer: function (p) {
        for (var i = 0, x = 0; i < k.length; i++) {
          var pw = k[i] === field ? p.getWidth() - x : k[i].getPreferredSize().width;
          k[i].setBounds(x, 0, pw, p.getHeight()); x += pw;
        }
      }
    }));
    panel.setPreferredSize(new Awt.Dimension(w, hh));
    panel.setOpaque(false);
    if (k[0] instanceof Sw.JLabel) k[0].putClientProperty("ocm.kind", kind(node));
    if (combo) {
      field.setRenderer(comboCell(field, isValue(node) ? codes(node) : {}));
      field.setMaximumRowCount(14);
      field.putClientProperty("JComboBox.isTableCellEditor", true);     // arrow keys walk the list, Enter chooses
      field.addPopupMenuListener(new (Java.extend(Sw.event.PopupMenuListener))({
        popupMenuWillBecomeVisible: function () {}, popupMenuWillBecomeInvisible: function () {},
        popupMenuCanceled: function () { Sw.SwingUtilities.invokeLater(function () { if (panel.getParent() === tree) tree.cancelEditing(); }); }
      }));
    }
    Sw.SwingUtilities.invokeLater(function () {                          // Swing has set its own size by now
      if (panel.getParent() !== tree) return;
      panel.setBounds(panel.getX(), panel.getY(), w, hh);
      panel.validate(); tree.repaint();
      field.requestFocusInWindow();
      if (combo && field.isShowing()) field.showPopup();
    });
  }

  // E-Sys's own Edit: its tree listener runs that action (if it's allowed) on a triple click
  function edit(tree, e) {
    var ls = tree.getMouseListeners(), own = /^com\.bmw\.esys\.gui\.AbstractTreeView\$\d+$/;
    for (var i = 0; i < ls.length; i++) if (own.test(String(ls[i].getClass().getName())))
      ls[i].mouseClicked(new Awt.event.MouseEvent(tree, e.getID(), e.getWhen(), e.getModifiers(), e.getX(), e.getY(), 3, false, 1));
  }

  function install(tree) {
    var own = tree.getCellRenderer();
    if (!own || !CAF.test(String(own.getClass().getName()))) return;
    tree.setCellRenderer(renderer(own));
    if (tree.getClientProperty("ocm.values")) return;
    tree.putClientProperty("ocm.values", true);
    tree.addContainerListener(new (Java.extend(Awt.event.ContainerAdapter))({
      componentAdded: function (e) { try { if (e.getChild() instanceof Sw.JPanel) editing(tree, e.getChild()); } catch (x) { once(x); } }
    }));
    tree.addMouseListener(new (Java.extend(Awt.event.MouseAdapter))({
      mouseClicked: function (e) {
        if (e.getClickCount() !== 2 || e.getButton() !== 1 || tree.isEditing()) return;
        var p = tree.getPathForLocation(e.getX(), e.getY()), n = p ? p.getLastPathComponent() : null;
        try { if (n && n.isLeaf() && n.isEditable()) { tree.setSelectionPath(p); edit(tree, e); } } catch (x) { once(x); }
      }
    }));
    var later = new Sw.Timer(120, function () {                          // the fields follow the window's width
      var ui = tree.getUI();
      if (!tree.isEditing() && ui.setLeftChildIndent) { ui.setLeftChildIndent(ui.getLeftChildIndent()); tree.repaint(); }
    });
    later.setRepeats(false);
    var port = tree.getParent(), width = port ? port.getWidth() : 0;
    if (port) port.addComponentListener(new (Java.extend(Awt.event.ComponentAdapter))({
      componentResized: function () { if (port.getWidth() !== width) { width = port.getWidth(); later.restart(); } }
    }));
    h.note("Coding values: readable names and wide fields in place");
  }
  function scan(c) {
    if (c instanceof Sw.JTree) { if (String(c.getClass().getName()) === TREE) install(c); return; }
    if (c instanceof Awt.Container) { var k = c.getComponents(); for (var i = 0; i < k.length; i++) scan(k[i]); }
  }
  Awt.Toolkit.getDefaultToolkit().addAWTEventListener(new Awt.event.AWTEventListener({ eventDispatched: function (e) {
    if (e.getID() !== Awt.event.ContainerEvent.COMPONENT_ADDED) return;
    var c = e.getChild();
    if (c instanceof Sw.CellRendererPane || !(c instanceof Awt.Container)) return;
    Sw.SwingUtilities.invokeLater(function () { try { if (c.getParent()) scan(c); } catch (x) { once(x); } });
  } }), Awt.AWTEvent.CONTAINER_EVENT_MASK);
  return { parse: parse };
})
