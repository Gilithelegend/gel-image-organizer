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

// Fill a selected field in the checked lane rows from comma-separated values.
function fillSeries() {
    const field = document.getElementById("series-field").value;
    const values = document.getElementById("series-values").value
        .split(",").map(value => value.trim());
    const rows = [...document.querySelectorAll("tr[data-lane-index]")]
        .filter(row => row.querySelector(".lane-select").checked);
    if (!rows.length || values.length !== rows.length) {
        window.alert("Select lanes and enter one value for each selected lane.");
        return;
    }

    rows.forEach((row, index) => {
        const key = `lane_${row.dataset.laneIndex}_${field}`;
        const controls = [...document.getElementsByName(key)];
        const select = controls.find(control => control.tagName === "SELECT");
        if (select) {
            if ([...select.options].some(option => option.value === values[index])) {
                select.value = values[index];
            } else {
                select.value = "__other__";
                document.getElementById(`other_${key}`).value = values[index];
            }
            updateOtherInput(select);
        } else if (controls[0]) {
            controls[0].value = values[index];
        }
    });
}

// Copy all editable values from one inclusive lane range onto another.
function copyLaneBlock() {
    const sourceStart = Number(document.getElementById("copy-start").value);
    const sourceEnd = Number(document.getElementById("copy-end").value);
    const targetStart = Number(document.getElementById("paste-start").value);
    const targetEnd = Number(document.getElementById("paste-end").value);
    const sourceCount = sourceEnd - sourceStart + 1;
    if (sourceCount < 1 || targetEnd - targetStart + 1 !== sourceCount) {
        window.alert("Choose valid ranges with the same number of lanes.");
        return;
    }

    for (let offset = 0; offset < sourceCount; offset++) {
        const source = document.querySelector(
            `tr[data-lane-index="${sourceStart + offset - 1}"]`
        );
        const target = document.querySelector(
            `tr[data-lane-index="${targetStart + offset - 1}"]`
        );
        if (!source || !target) {
            window.alert("The selected lane range is outside this gel.");
            return;
        }
        const fieldNames = new Set(
            [...source.querySelectorAll("[data-field-key]")]
                .map(control => control.dataset.fieldKey.replace(/^lane_\d+_/, ""))
        );
        fieldNames.forEach(fieldName => {
            const sourceControls = [...source.querySelectorAll("[data-field-key]")]
                .filter(control =>
                    control.dataset.fieldKey ===
                    `lane_${sourceStart + offset - 1}_${fieldName}`
                );
            const targetControls = [...target.querySelectorAll("[data-field-key]")]
                .filter(control =>
                    control.dataset.fieldKey ===
                    `lane_${targetStart + offset - 1}_${fieldName}`
                );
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
        });
        target.querySelector(".lane-select").checked = false;
        target.querySelectorAll("select[data-other-input]")
            .forEach(updateOtherInput);
    }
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
