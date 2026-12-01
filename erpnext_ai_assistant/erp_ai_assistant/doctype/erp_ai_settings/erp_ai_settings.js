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
    frm.add_custom_button(__("Rebuild RDF"), () => {
      frm.call("rebuild_rdf").then((r) => frappe.msgprint(__("RDF rebuilt: {0}", [JSON.stringify(r.message)])));
    });
    frm.add_custom_button(__("Reindex RAG"), () => {
      frm.call("reindex_rag").then(() => frappe.msgprint(__("RAG reindexed")));
    });
  },
});
