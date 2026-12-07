frappe.ui.form.on("ERP AI Settings", {
  refresh(frm) {
    frm.add_custom_button(__("Test model key"), () => {
      frm.call("test_model_key").then((r) => {
        const out = r.message || {};
        frappe.msgprint({
          title: out.ok ? __("Model key works") : __("Model key failed"),
          indicator: out.ok ? "green" : "red",
          message: frappe.utils.escape_html(out.message || ""),
        });
      });
    });
    frm.add_custom_button(__("Check Frappe Flow"), () => {
      frm.call("flow_status").then((r) => {
        const out = r.message || {};
        const esc = frappe.utils.escape_html;
        const lines = [];
        if (!out.available) {
          lines.push(__("Frappe Flow is not on this site. It comes with Frappe v16.60 and later."));
        } else {
          lines.push(out.ready ? __("Frappe Flow has a connected model.") : __("Frappe Flow is installed, with no connected model yet."));
          if ((out.models || []).length) lines.push(__("Flow models: {0}", [esc(out.models.join(", "))]));
          lines.push(
            out.agent
              ? __("Flow agent: {0}", [esc(out.agent)])
              : __("The assistant's Flow agent is not added yet. Run bench migrate after connecting a model.")
          );
          if (!out.tools_offered) lines.push(__("Offer the Assistant in Frappe Flow is off."));
        }
        if (out.panel_source === "flow") lines.push(__("The panel uses Flow's model {0}.", [esc(out.panel_model || "")]));
        else if (out.panel_source === "own") lines.push(__("The panel uses the API key on the Model tab ({0}).", [esc(out.panel_model || "")]));
        else lines.push(__("The panel has no model yet."));
        frappe.msgprint({
          title: __("Frappe Flow"),
          indicator: out.available && out.ready ? "green" : "orange",
          message: lines.join("<br>"),
        });
      });
    });
    frm.add_custom_button(__("Rebuild RDF"), () => {
      frm.call("rebuild_rdf").then((r) => frappe.msgprint(__("RDF rebuilt: {0}", [JSON.stringify(r.message)])));
    });
    frm.add_custom_button(__("Reindex RAG"), () => {
      frm.call("reindex_rag").then(() => frappe.msgprint(__("RAG reindexed")));
    });
  },
});
