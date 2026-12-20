// Engine module: connecting to a car, the way E-Sys's Connect dialog does it.
//
// E-Sys's own ConnectionDialog is created but never shown: its target list, interface fields and Connect button
// are filled and pressed from here, so E-Sys runs exactly its own connect code (checks, saving the connection,
// reading the vehicle parameters, status bar, SWL-Sec). Disconnecting goes through E-Sys's toolbar controller.
//
//   conn.options                       targets [{index, project, vehicleInfo, label}], interfaces, last settings
//   conn.connect {index, type, url, readParams, series, iStep}
//                                      type: gateway_url | icom_ethernet | icom_d_can | vin | bus
//   conn.disconnect
(function (engine) {
  var Sw = javax.swing;
  var dlg = null;

  function toolbarController() {
    return engine.fieldOf(engine.frame(), "toolBarControllerWrapper").getObject();
  }
  function newDialog() {
    var tc = toolbarController();
    var D = Java.type("com.bmw.esys.gui.control.ConnectionDialog");
    var d = new D(engine.frame(), engine.fieldOf(tc, "connectionController"));
    d.initializeConnectionSettings();      // E-Sys reads the targets from psdzdata and fills in the last settings
    return d;
  }
  function setField(obj, name, v) {
    var f = obj.getClass().getDeclaredField(name);
    f.setAccessible(true);
    f.set(obj, v);
  }
  function jList(d) { return engine.fieldOf(engine.fieldOf(d, "panelTarget"), "jList"); }
  function pi(d) { return engine.fieldOf(d, "panelInterface"); }
  function pv(d) { return engine.fieldOf(d, "panelVehicle"); }

  engine.op("conn.options", function () {
    if (Java.type("com.bmw.esys.domain.psdz.PsdzConnection").isConnected()) return { connected: true, targets: [] };
    if (dlg) { try { dlg.dispose(); } catch (e) {} }
    dlg = newDialog();
    var model = jList(dlg).getModel(), targets = [];
    for (var i = 0; i < model.getSize(); i++) {
      var t = model.getElementAt(i);
      targets.push({ index: i, project: engine.str(t.getProject()), vehicleInfo: engine.str(t.getVehicleInfo()),
                     label: engine.str(t.toString()), direct: !!t.isDirect() });
    }
    var p = pi(dlg), sel = jList(dlg).getSelectedIndex();
    var type = engine.fieldOf(p, "jRadioButtonZGW").isSelected() ? "gateway_url"
             : engine.fieldOf(p, "jRadioButtonIcomEthernet").isSelected() ? "icom_ethernet"
             : engine.fieldOf(p, "jRadioButtonIcomCan").isSelected() ? "icom_d_can"
             : engine.fieldOf(p, "jRadioButtonB2V").isSelected() ? "vin" : "bus";
    var v = pv(dlg);
    return { connected: false, targets: targets, selected: sel,
             type: type, url: engine.str(engine.fieldOf(p, "jTextFieldZGW").getText()),
             icomEthernet: engine.str(engine.fieldOf(p, "jTextFieldIcomEthernet").getText()),
             icomCan: engine.str(engine.fieldOf(p, "jTextFieldIcomCan").getText()),
             readParams: !!engine.fieldOf(v, "optionRead").isSelected() };
  }, { ui: true });

  engine.op("conn.connect", function (a) {
    if (!dlg) dlg = newDialog();
    var list = jList(dlg);
    if (a.index === undefined || a.index < 0 || a.index >= list.getModel().getSize()) throw "pick a target first";
    list.setSelectedIndex(a.index);
    var p = pi(dlg);
    var radios = { gateway_url: "jRadioButtonZGW", icom_ethernet: "jRadioButtonIcomEthernet", icom_d_can: "jRadioButtonIcomCan",
                   vin: "jRadioButtonB2V", bus: "jRadioButtonBus" };
    var texts = { gateway_url: "jTextFieldZGW", icom_ethernet: "jTextFieldIcomEthernet", icom_d_can: "jTextFieldIcomCan" };
    var type = a.type || "gateway_url";
    if (!radios[type]) throw "unknown connection type " + type;
    var r = engine.fieldOf(p, radios[type]);
    if (!r.isSelected()) r.doClick();
    if (texts[type] && a.url) engine.fieldOf(p, texts[type]).setText(a.url);
    var v = pv(dlg);
    var opt = engine.fieldOf(v, a.readParams === false ? "optionEnter" : "optionRead");
    if (!opt.isSelected()) opt.doClick();
    if (a.readParams === false) {
      if (a.series) engine.fieldOf(v, "series").setSelectedItem(a.series);
      if (a.iStep) engine.fieldOf(v, "iStepShipment").setSelectedItem(a.iStep);
    }
    var d = dlg;
    engine.fieldOf(d, "buttonConnect").doClick();          // E-Sys's own connect (it disposes the dialog when done)
    var PC = Java.type("com.bmw.esys.domain.psdz.PsdzConnection");
    if (PC.isConnected()) {                                // what ToolbarController does after its dialog closes
      try { engine.frame().getToolbar().setConnectActionState(true, d.getConnectionInfo()); } catch (e) {}
      try { setField(toolbarController(), "openConnectionAllowed", false); } catch (e) {}   // the toolbar button now disconnects
      dlg = null;
    }
    return { connected: !!PC.isConnected() };
  }, { ui: true });

  engine.op("conn.disconnect", function () {
    var PC = Java.type("com.bmw.esys.domain.psdz.PsdzConnection");
    if (!PC.isConnected()) return { connected: false };
    toolbarController().openDialogConnection(false);       // E-Sys's disconnect, without its "really?" question
    return { connected: !!PC.isConnected() };
  }, { ui: true });
});
