import assert from "node:assert/strict";
import { computed, createRenderer, defineComponent, h } from "vue";
import { useDepotMaintainPlanEditor } from "../src/features/depot/useDepotMaintainPlanEditor";
import { useDepotState } from "../src/features/depot/useDepotState";

const renderer = createRenderer<any, any>({
    patchProp() {},
    insert() {},
    remove() {},
    createElement: () => ({}),
    createText: () => ({}),
    createComment: () => ({}),
    setText() {},
    setElementText() {},
    parentNode: () => null,
    nextSibling: () => null,
});
async function check(itemFails: boolean, inventoryFails: boolean) {
    const requests: Array<{ path: string; body: any }> = [];
    let state!: ReturnType<typeof useDepotState>;
    const panel = {
        request: async (_method: string, path: string, body: any) => {
            requests.push({ path, body });
            const failed = path.endsWith("/items") ? itemFails : inventoryFails;
            return failed
                ? { ok: true, status: 200, data: { code: 500, message: "unavailable" } }
                : {
                      ok: true,
                      status: 200,
                      data: path.endsWith("/items")
                          ? { code: 200, data: [{ value: "30012", label: "固源岩" }] }
                          : {
                                code: 200,
                                data: [{ value: "30012", label: "42" }],
                                recognizedAt: "time",
                            },
                  };
        },
    };
    const app = renderer.createApp(
        defineComponent({
            setup() {
                state = useDepotState({
                    panel: panel as any,
                    disabled: computed(() => false),
                    scriptId: computed(() => "script"),
                    userId: computed(() => "user"),
                    formData: {},
                    handleFieldSave: async () => {},
                    withEditors: false,
                });
                return () => h("div");
            },
        }),
    );
    app.mount({});
    await state.loadDepotItemsAndInventory();
    assert.deepEqual(
        state.depotItemOptions.value,
        itemFails ? [] : [{ value: "30012", label: "固源岩" }],
    );
    assert.equal(state.depotItemOptionsError.value, itemFails ? "unavailable" : "");
    assert.deepEqual(state.depotInventory.value, inventoryFails ? {} : { "30012": 42 });
    assert.equal(state.depotInventoryTime.value, inventoryFails ? "" : "time");
    assert.equal(state.depotItemOptionsLoading.value, false);
    assert.deepEqual(requests.find((r) => r.path.endsWith("/items"))?.body, { scriptId: "script" });
    assert.deepEqual(requests.find((r) => r.path.endsWith("/inventory"))?.body, {
        script: { scriptId: "script" },
        userId: "user",
    });
    app.unmount();
}
await check(false, true);
await check(true, false);
await check(false, false);

// 旧活动关保存后会迁移为当期材料关。只有等待这次回读时才需要暂停表格输入。
for (const legacy of [true, false]) {
    let release!: () => void;
    const reading = new Promise<void>(resolve => { release = resolve });
    const editor = useDepotMaintainPlanEditor({
        eventMode: true,
        getSavedPlans: () => JSON.stringify([{
            StageType: legacy ? "activity" : "material",
            StageIndex: 1,
            DropCount: 100,
            LegacyActivityFirst: legacy,
        }]),
        savePlans: () => reading,
        isLoading: () => false,
        loadStageCandidates: async () => {},
        getBestStage: () => undefined,
    });
    editor.plans.value[0]!.Skip = true;
    const saved = editor.savePlans();
    assert.equal(editor.migrating.value, legacy);
    release();
    await saved;
    assert.equal(editor.migrating.value, false);
    editor.dispose();
}

// 两条旧材料计划可能回退到同一关。手改的目标优先，其余旧行仍交由后端迁移。
{
    const old = [
        { StageType: "material", StageIndex: 1, DropCount: 20, LegacyIndex: true, MedicineCount: 2 },
        { StageType: "material", StageIndex: 2, DropCount: 80, LegacyIndex: true },
    ];
    let payload = "";
    const editor = useDepotMaintainPlanEditor({
        eventMode: true,
        getSavedPlans: () => JSON.stringify(old),
        savePlans: async value => { payload = value },
        isLoading: () => false,
        loadStageCandidates: async () => {},
        getBestStage: () => undefined,
    });
    const plan = editor.editEventPlan({ StageType: "material", StageIndex: 1, DropCount: 30 });
    plan.DropCount = 30;
    await editor.savePlans();
    assert.deepEqual(JSON.parse(payload), [
        { StageType: "material", StageIndex: 1, DropCount: 30, MedicineCount: 2 },
        old[1],
    ]);
    editor.dispose();
}
