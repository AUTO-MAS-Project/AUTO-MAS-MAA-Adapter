import assert from "node:assert/strict";
import { buildCultivateOperatorViews } from "../src/features/cultivation/cultivateGoalLines";
import { labelWeekday } from "../src/features/stage/stage";
import { planEditorKey } from "../src/features/stage/planEditorKey";
import { ANNIHILATION_WEEKDAY_OPTIONS, summarizeAnnihilation } from "../src/features/pipeline/taskSummaries";
import { getDefaultMAAUserData } from "../src/features/pipeline/userDefaults";

assert.equal(labelWeekday("monday", "zh_CN"), "星期一");
assert.equal(labelWeekday("sunday", "en"), "Sunday");

// 剿灭开始日保存的是枚举值，和计划表的小写分组名不同。
const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
assert.deepEqual(ANNIHILATION_WEEKDAY_OPTIONS.map(option => option.value), days);
assert.equal(getDefaultMAAUserData().task.annihilation_start_weekday, days[0]);
for (const [index, day] of days.entries()) {
    assert.ok(summarizeAnnihilation("Annihilation", day, false).includes("周" + "一二三四五六日"[index] + "起"));
}

for (const [field, key] of Object.entries({
    medicine_numb: "MedicineNumb",
    series_numb: "SeriesNumb",
    stage: "Stage",
    stage_1: "Stage_1",
    stage_2: "Stage_2",
    stage_3: "Stage_3",
    seriesAuto: "seriesAuto",
}))
    assert.equal(planEditorKey(field), key);
const view = buildCultivateOperatorViews({
    rows: [{ operatorId: "op", rawGoals: [{ kind: "mastery", target_id: "skill", to_level: 5 }] }],
    catalog: [
        {
            value: "op",
            label: "Operator",
            rarity: 6,
            profession: "",
            maxElite: 2,
            maxSkillLevel: 7,
            dataMissing: false,
            skills: [{ value: "skill", label: "Skill", maxLevel: 3, skillIndex: 1 }],
            modules: [],
        },
    ],
    progressions: [],
    showModules: false,
    t: (key, params) =>
        key.endsWith("maaCultivateSkillName")
            ? `${params?.name} (${params?.skill})`
            : key.endsWith("maaCultivateSkill1")
              ? "Skill 1"
              : key.endsWith("maaCultivateGoalLevel2")
                ? "Level 2"
                : key,
})[0];
const line = view.groups.find((group) => group.kind === "mastery")!.lines[0];
assert.equal(line.label, "Skill (Skill 1)");
assert.equal(line.options.find((option) => option.value === 2)?.label, "Level 2");
assert.equal(line.options.find((option) => option.value === 5)?.label, "5");
assert.equal(line.levelLabel, "5");
assert.equal(line.overLimit, true);
