// Show the extra text box only when a dropdown's "other" item is selected.
function updateOtherInput(select) {
    const input = document.getElementById(select.dataset.otherInput);
    input.classList.toggle("visible", select.value === "__other__");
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
async function addOption(button) {
    const option = window.prompt("New dropdown option:");
    if (!option || !option.trim()) {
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
                    field: button.dataset.fieldName,
                    option: option.trim()
                })
            }
        );
    } catch (error) {
        window.alert(`The option could not be saved: ${error.message}`);
        return;
    }
    if (!response.ok) {
        window.alert("The option could not be saved.");
        return;
    }

    const result = await response.json();
    const select = button.parentElement.querySelector("select");
    const item = document.createElement("option");
    item.value = result.option;
    item.textContent = result.option;
    select.add(item, select.querySelector('[value="__other__"]'));
    select.value = result.option;
    updateOtherInput(select);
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

// Save the controls from one lane so overlapping copies do not cascade.
function captureLaneValues(row) {
    const values = {};
    row.querySelectorAll("[data-field-key]").forEach(control => {
        const fieldName = control.dataset.fieldKey.replace(/^lane_\d+_/, "");
        values[fieldName] ??= [];
        values[fieldName].push({
            value: control.value,
            checked: control.checked,
            type: control.type
        });
    });
    return values;
}

// Apply one saved lane's field values to another lane.
function applyLaneValues(row, values) {
    const laneIndex = row.dataset.laneIndex;
    Object.entries(values).forEach(([fieldName, sourceControls]) => {
        const targetControls = [...row.querySelectorAll("[data-field-key]")]
            .filter(control => control.dataset.fieldKey ===
                `lane_${laneIndex}_${fieldName}`);
        if (sourceControls[0]?.type === "checkbox") {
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
    });
}

// Copy a source lane range repeatedly into an inclusive target range.
function copyLaneBlock() {
    const sourceStart = Number(document.getElementById("copy-start").value);
    const sourceEnd = Number(document.getElementById("copy-end").value);
    const targetStart = Number(document.getElementById("paste-start").value);
    const targetEnd = Number(document.getElementById("paste-end").value);
    const rows = [...document.querySelectorAll("tr[data-lane-index]")];
    if (![sourceStart, sourceEnd, targetStart, targetEnd]
        .every(Number.isInteger)) {
        window.alert("Lane numbers must be whole numbers.");
        return;
    }
    if (sourceStart < 1 || sourceEnd < sourceStart) {
        window.alert("The source range must start at or before its end.");
        return;
    }
    if (targetStart < 1 || targetEnd < targetStart) {
        window.alert("The target range must start at or before its end.");
        return;
    }
    if (sourceEnd > rows.length || targetEnd > rows.length) {
        window.alert(`Lane ranges must stay between 1 and ${rows.length}.`);
        return;
    }

    const sourceLanes = rows.slice(sourceStart - 1, sourceEnd)
        .map(captureLaneValues);
    rows.slice(targetStart - 1, targetEnd).forEach((target, index) => {
        applyLaneValues(target, sourceLanes[index % sourceLanes.length]);
        target.querySelector(".lane-select").checked = false;
    });
}

document.querySelectorAll("select[data-other-input]").forEach(select => {
    updateOtherInput(select);
    select.addEventListener("change", () => updateOtherInput(select));
});
document.querySelectorAll(".tag-choice")
    .forEach(button => button.addEventListener("click", () => addTag(button)));
document.querySelectorAll(".add-option")
    .forEach(button => button.addEventListener("click", () => addOption(button)));
document.getElementById("fill-series")
    ?.addEventListener("click", fillSeries);
document.getElementById("copy-lanes")
    ?.addEventListener("click", copyLaneBlock);
document.querySelectorAll(".all-lanes-row [data-field-key]")
    .forEach(control => {
        control.addEventListener("change", () => fillAllLanes(control));
        if (control.tagName !== "SELECT") {
            control.addEventListener("input", () => fillAllLanes(control));
        }
    });
