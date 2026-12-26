// Show the extra text box only when a dropdown's "other" item is selected.
function updateOtherInput(select) {
    const show = select.value === "__other__";
    if (select.dataset.otherInput) {
        document.getElementById(select.dataset.otherInput)
            .classList.toggle("visible", show);
    }
    if (select.dataset.otherLabel) {
        document.getElementById(select.dataset.otherLabel)
            .classList.toggle("visible", show);
    }
}

// Add a project tag button's value to the tag box only once.
function addTag(button) {
    const input = document.getElementById("tags");
    const currentTags = input.value.replaceAll(",", " ").split(/\s+/)
        .map(tag => tag.replace(/^#+/, "").toLowerCase())
        .filter(Boolean);
    if (!currentTags.includes(button.dataset.tag)) {
        input.value = [...currentTags, `#${button.dataset.tag}`].join(" ");
    }
}

// Add one new dropdown choice to the project's JSON settings file.
async function addOption(select) {
    const previousValue = select.dataset.previousValue || "";
    const option = window.prompt("New dropdown option:");
    if (!option || !option.trim()) {
        select.value = previousValue;
        updateOtherInput(select);
        return;
    }

    const project = document.body.dataset.project;
    let response;
    try {
        response = await fetch(
            `/project/${encodeURIComponent(project)}/options`,
            {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({
                    field: select.dataset.fieldName,
                    option: option.trim()
                })
            }
        );
    } catch (error) {
        window.alert(`The option could not be saved: ${error.message}`);
        select.value = previousValue;
        updateOtherInput(select);
        return;
    }
    if (!response.ok) {
        window.alert(`The option could not be saved (HTTP ${response.status}).`);
        select.value = previousValue;
        updateOtherInput(select);
        return;
    }

    const result = await response.json();
    const matchingSelects = [...document.querySelectorAll(
        "select[data-field-name]"
    )].filter(item => item.dataset.fieldName === select.dataset.fieldName);
    matchingSelects.forEach(item => {
        if ([...item.options].some(optionItem =>
            optionItem.value === result.option
        )) {
            return;
        }
        const newOption = document.createElement("option");
        newOption.value = result.option;
        newOption.textContent = result.option;
        const otherOption = item.querySelector('[value="__other__"]');
        const addOptionItem = item.querySelector('[value="__add_option__"]');
        item.add(newOption, otherOption || addOptionItem);
    });
    select.value = result.option;
    select.dataset.previousValue = result.option;
    updateOtherInput(select);
}

// Handle the two special choices that appear at the end of dropdowns.
async function changeDropdown(select) {
    if (select.value === "__add_option__") {
        await addOption(select);
        return;
    }
    updateOtherInput(select);
    select.dataset.previousValue = select.value;
}

// Copy one field's browser controls, including checkboxes and Other values.
function copyControls(sourceControls, targetControls) {
    if (!sourceControls.length || !targetControls.length) {
        return;
    }
    if (sourceControls[0].type === "checkbox") {
        const checkedValues = new Set(
            sourceControls.filter(control => control.checked)
                .map(control => control.value)
        );
        targetControls.forEach(control => {
            control.checked = checkedValues.has(control.value);
        });
    } else {
        sourceControls.forEach((control, index) => {
            if (targetControls[index]) {
                targetControls[index].value = control.value;
            }
        });
    }
    targetControls.filter(control => control.tagName === "SELECT")
        .forEach(updateOtherInput);
}

// Put one chosen All lanes value into that field in every lane.
function fillAllLanes(control) {
    const fieldName = control.dataset.fieldKey.replace(/^all_/, "");
    const sourceControls = [...document.querySelectorAll(
        ".all-lanes-row [data-field-key]"
    )].filter(item => item.dataset.fieldKey === `all_${fieldName}`);
    document.querySelectorAll("tr[data-lane-index]").forEach(row => {
        const laneIndex = row.dataset.laneIndex;
        const targetControls = [...row.querySelectorAll("[data-field-key]")]
            .filter(item => item.dataset.fieldKey ===
                `lane_${laneIndex}_${fieldName}`);
        copyControls(sourceControls, targetControls);
    });
}

// Fill checked lane rows with one value or one value for each selected row.
function fillSeries() {
    const field = document.getElementById("series-field").value;
    const values = document.getElementById("series-values").value
        .split(",").map(value => value.trim());
    const rows = [...document.querySelectorAll("tr[data-lane-index]")]
        .filter(row => row.querySelector(".lane-select").checked);
    if (!rows.length) {
        window.alert("Select at least one lane first.");
        return;
    }
    if (values.length !== 1 && values.length !== rows.length) {
        window.alert(
            `You selected ${rows.length} lanes but entered ${values.length} values. ` +
            `Enter one value or exactly ${rows.length} values.`
        );
        return;
    }

    rows.forEach((row, index) => {
        const key = `lane_${row.dataset.laneIndex}_${field}`;
        const controls = [...row.querySelectorAll("[data-field-key]")]
            .filter(control => control.dataset.fieldKey === key);
        const value = values.length === 1 ? values[0] : values[index];
        const select = controls.find(control => control.tagName === "SELECT");
        if (select) {
            if ([...select.options].some(option => option.value === value)) {
                select.value = value;
            } else {
                select.value = "__other__";
                document.getElementById(`other_${key}`).value = value;
            }
            updateOtherInput(select);
        } else if (controls[0]?.type === "checkbox") {
            controls.forEach(control => {
                control.checked = control.value === value;
            });
        } else if (controls[0]) {
            controls[0].value = value;
        }
    });
}

// Fill only blank gel fields when the selected gel type has a preset.
function applyGelTypePreset(select) {
    const preset = window.gelTypePresets?.[select.value] || {};
    Object.entries(preset).forEach(([name, value]) => {
        const key = `gel_${name}`;
        const controls = [...document.querySelectorAll("[data-field-key]")]
            .filter(control => control.dataset.fieldKey === key);
        if (!controls.length) {
            return;
        }
        if (controls[0].type === "checkbox") {
            if (controls.some(control => control.checked)) {
                return;
            }
            const values = Array.isArray(value) ? value : [value];
            controls.forEach(control => {
                control.checked = values.includes(control.value);
            });
        } else {
            if (controls[0].value) {
                return;
            }
            const control = controls.find(item => item.tagName === "SELECT");
            if (control && ![...control.options].some(
                option => option.value === String(value)
            )) {
                control.value = "__other__";
                document.getElementById(`other_${key}`).value = value;
                updateOtherInput(control);
            } else {
                controls[0].value = value;
            }
        }
    });
}

document.querySelectorAll("select[data-field-name]").forEach(select => {
    select.dataset.previousValue = select.value;
    updateOtherInput(select);
    select.addEventListener("change", () => changeDropdown(select));
});
document.getElementById("gel_gel_type")
    ?.addEventListener("change", event => applyGelTypePreset(event.target));
document.querySelectorAll(".tag-choice")
    .forEach(button => button.addEventListener("click", () => addTag(button)));
document.getElementById("fill-series")
    ?.addEventListener("click", fillSeries);
document.querySelectorAll(".all-lanes-row [data-field-key]")
    .forEach(control => {
        control.addEventListener("change", () => fillAllLanes(control));
        if (control.tagName !== "SELECT") {
            control.addEventListener("input", () => fillAllLanes(control));
        }
    });
