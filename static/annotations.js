let isDirty = false;
let isSubmitting = false;
let savedStatusTimer = null;

// Show that the form has changes which have not been saved.
function markUnsaved() {
    if (isSubmitting) {
        return;
    }
    isDirty = true;
    const status = document.getElementById("save-status");
    if (status) {
        status.textContent = "Unsaved changes";
        status.dataset.state = "dirty";
    }
}

// Clear the short saved message after a few seconds.
function clearSavedStatus() {
    const status = document.getElementById("save-status");
    if (!isDirty && status?.dataset.state === "saved") {
        status.textContent = "";
        status.dataset.state = "";
    }
}

// Show a short confirmation after the server saves the annotation.
function showSavedStatus() {
    const status = document.getElementById("save-status");
    if (!status) {
        return;
    }
    isDirty = false;
    status.textContent = "Saved";
    status.dataset.state = "saved";
    window.clearTimeout(savedStatusTimer);
    savedStatusTimer = window.setTimeout(clearSavedStatus, 3000);
}

// Ask before leaving the page if annotation edits are still unsaved.
function confirmUnsavedNavigation(event) {
    if (!isDirty || isSubmitting) {
        return;
    }
    event.preventDefault();
    event.returnValue = "";
}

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
        markUnsaved();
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
                    option: option.trim(),
                    source_experiment_type:
                        select.dataset.fieldName === "experiment_type"
                            ? previousValue
                            : ""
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
    if (select.dataset.fieldName === "experiment_type") {
        window.bandNamesByExperiment[result.option] = result.band_category;
        window.projectBandNames = result.band_names;
        updateBandNameOptions();
    }
}

// Handle the two special choices that appear at the end of dropdowns.
async function changeDropdown(select) {
    if (select.value === "__add_option__") {
        const previousValue = select.dataset.previousValue || "";
        await addOption(select);
        if (select.value !== previousValue) {
            markUnsaved();
        }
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
    markUnsaved();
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
    markUnsaved();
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

let bands = Array.isArray(window.savedBands)
    ? window.savedBands.map(band => ({...band, lanes: [...band.lanes]}))
    : [];
let selectedBandIndex = null;
let draggedBand = null;
let dragStartPosition = null;
let addingBand = false;

// Return the band-name list selected by the current experiment type.
function currentBandCategory() {
    const experimentType = document.getElementById("gel_experiment_type");
    return window.bandNamesByExperiment?.[experimentType?.value];
}

// Return the current experiment's band names or all project names.
function currentBandNames() {
    const category = currentBandCategory();
    const names = window.projectBandNames?.[category];
    if (Array.isArray(names) && names.length) {
        return names;
    }
    return [...new Set(Object.values(window.projectBandNames || {}).flat())];
}

// Refresh the hidden band data and the empty-table message.
function syncBands() {
    const hiddenInput = document.getElementById("bands-json");
    if (hiddenInput) {
        hiddenInput.value = JSON.stringify(bands);
    }
    const emptyMessage = document.getElementById("band-empty-message");
    if (emptyMessage) {
        emptyMessage.hidden = bands.length > 0;
    }
}

// Highlight a band line and its matching table row.
function selectBand(index) {
    selectedBandIndex = index;
    document.querySelectorAll(".band-line").forEach((line, lineIndex) => {
        line.classList.toggle("selected", lineIndex === index);
    });
    document.querySelectorAll("#band-list tr").forEach((row, rowIndex) => {
        row.classList.toggle("selected", rowIndex === index);
    });
}

// Update the band name options after the experiment type changes.
function updateBandNameOptions() {
    const addButton = document.getElementById("add-band");
    if (!addButton) {
        return;
    }
    renderBands();
}

// Build one band-name dropdown using the project's settings.
function makeBandNameSelect(band, index) {
    const select = document.createElement("select");
    const category = currentBandCategory();
    const categoryNames = window.projectBandNames?.[category] || [];
    const listCategory = categoryNames.length ? category : "custom";
    select.dataset.fieldName = `band_names:${listCategory}`;
    const names = currentBandNames();
    names.forEach(name => {
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        select.add(option);
    });
    if (band.name && !names.includes(band.name)) {
        const oldName = document.createElement("option");
        oldName.value = band.name;
        oldName.textContent = band.name;
        select.add(oldName);
    }
    const addOptionItem = document.createElement("option");
    addOptionItem.value = "__add_option__";
    addOptionItem.textContent = "Add new option...";
    select.add(addOptionItem);
    if (band.name) {
        select.value = band.name;
    } else if (names.length) {
        select.value = names[0];
    }
    select.dataset.previousValue = select.value;
    select.addEventListener("change", async () => {
        const previousValue = select.dataset.previousValue;
        await changeDropdown(select);
        if (select.value !== "__add_option__" && select.value !== previousValue) {
            bands[index].name = select.value;
            select.dataset.previousValue = select.value;
            syncBands();
            markUnsaved();
        }
    });
    return select;
}

// Build one table row with editable name and lane checkboxes.
function makeBandRow(band, index, laneCount) {
    const row = document.createElement("tr");
    row.dataset.bandRowIndex = index;
    row.addEventListener("mouseenter", () => selectBand(index));
    row.addEventListener("click", () => selectBand(index));

    const nameCell = document.createElement("td");
    nameCell.append(makeBandNameSelect(band, index));
    row.append(nameCell);

    for (let lane = 1; lane <= laneCount; lane += 1) {
        const cell = document.createElement("td");
        const label = document.createElement("label");
        label.className = "band-lane-choice";
        const checkbox = document.createElement("input");
        checkbox.className = "band-lane";
        checkbox.type = "checkbox";
        checkbox.value = lane;
        checkbox.checked = band.lanes.includes(lane);
        checkbox.setAttribute("aria-label", `Band is in lane ${lane}`);
        checkbox.addEventListener("change", () => {
            band.lanes = [...row.querySelectorAll(".band-lane:checked")]
                .map(control => Number(control.value));
            syncBands();
            markUnsaved();
        });
        label.append(checkbox, ` ${lane}`);
        cell.append(label);
        row.append(cell);
    }

    const actions = document.createElement("td");
    const allButton = document.createElement("button");
    allButton.type = "button";
    allButton.textContent = "All";
    allButton.addEventListener("click", () => setBandLanes(band, row, true));
    const noneButton = document.createElement("button");
    noneButton.type = "button";
    noneButton.textContent = "None";
    noneButton.addEventListener("click", () => setBandLanes(band, row, false));
    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.textContent = "Remove";
    removeButton.addEventListener("click", event => {
        event.stopPropagation();
        removeBand(index);
    });
    actions.append(allButton, " ", noneButton, " ", removeButton);
    row.append(actions);
    return row;
}

// Tick or untick every lane in one band's table row.
function setBandLanes(band, row, checked) {
    row.querySelectorAll(".band-lane").forEach(control => {
        control.checked = checked;
    });
    band.lanes = checked
        ? [...row.querySelectorAll(".band-lane")].map(control =>
            Number(control.value))
        : [];
    syncBands();
    markUnsaved();
}

// Draw percentage-positioned lines and render the lane table.
function renderBands() {
    const markerLayer = document.getElementById("band-marker-layer");
    const bandList = document.getElementById("band-list");
    if (!markerLayer || !bandList) {
        return;
    }
    const previouslySelected = bands[selectedBandIndex] || null;
    bands.sort((left, right) => left.position - right.position);
    selectedBandIndex = previouslySelected
        ? bands.indexOf(previouslySelected)
        : null;
    markerLayer.replaceChildren();
    bandList.replaceChildren();
    const laneCount = Number(
        document.getElementById("band-editor").dataset.laneCount
    );
    bands.forEach((band, index) => {
        const line = document.createElement("div");
        line.className = "band-line";
        line.dataset.bandIndex = index;
        line.style.top = `${band.position}%`;
        line.setAttribute("role", "button");
        line.setAttribute("aria-label", `${band.name}, band line`);
        line.addEventListener("pointerdown", event => startBandDrag(event, band));
        line.addEventListener("mouseenter", () => selectBand(index));
        markerLayer.append(line);
        bandList.append(makeBandRow(band, index, laneCount));
    });
    if (selectedBandIndex !== null && selectedBandIndex < bands.length) {
        selectBand(selectedBandIndex);
    }
    syncBands();
}

// Remove a band from the unsaved annotation.
function removeBand(index) {
    bands.splice(index, 1);
    selectedBandIndex = null;
    renderBands();
    markUnsaved();
}

// Convert a pointer position to a percentage of the displayed picture.
function bandPositionFromPointer(event) {
    const bounds = document.getElementById("band-image-wrapper")
        .getBoundingClientRect();
    return Math.min(100, Math.max(
        0,
        ((event.clientY - bounds.top) / bounds.height) * 100
    ));
}

// Start dragging a saved band line to a new height.
function startBandDrag(event, band) {
    if (event.button !== 0) {
        return;
    }
    if (addingBand) {
        cancelBandPlacement();
    }
    event.preventDefault();
    draggedBand = band;
    dragStartPosition = band.position;
    selectedBandIndex = bands.indexOf(band);
    selectBand(selectedBandIndex);
    event.currentTarget.setPointerCapture(event.pointerId);
}

// Move a band line or the guide line with the pointer.
function handlePicturePointerMove(event) {
    const position = bandPositionFromPointer(event);
    if (draggedBand) {
        draggedBand.position = position;
        const line = document.querySelector(
            `.band-line[data-band-index="${bands.indexOf(draggedBand)}"]`
        );
        if (line) {
            line.style.top = `${position}%`;
        }
        return;
    }
    if (addingBand) {
        document.getElementById("band-guide-line").style.top = `${position}%`;
    }
}

// Finish a drag, order the table, and mark moved bands as unsaved.
function finishBandDrag() {
    if (!draggedBand) {
        return;
    }
    const moved = draggedBand.position !== dragStartPosition;
    bands.sort((left, right) => left.position - right.position);
    selectedBandIndex = bands.indexOf(draggedBand);
    draggedBand = null;
    dragStartPosition = null;
    renderBands();
    if (moved) {
        markUnsaved();
    }
}

// Turn on the explicit mode for adding a band line.
function startBandPlacement() {
    addingBand = true;
    document.getElementById("band-image-wrapper")
        .classList.add("add-band-mode");
    document.getElementById("cancel-band").hidden = false;
    document.getElementById("band-mode-hint").hidden = false;
}

// Leave band-placement mode without adding a band.
function cancelBandPlacement() {
    addingBand = false;
    document.getElementById("band-image-wrapper")
        .classList.remove("add-band-mode");
    document.getElementById("cancel-band").hidden = true;
    document.getElementById("band-mode-hint").hidden = true;
}

// Add a band at the clicked picture height and end placement mode.
function handlePictureClick(event) {
    if (!addingBand || event.target.closest(".band-line")) {
        return;
    }
    const names = currentBandNames();
    const laneCount = Number(
        document.getElementById("band-editor").dataset.laneCount
    );
    const band = {
        name: names[0] || "",
        position: bandPositionFromPointer(event),
        lanes: Array.from({length: laneCount}, (_, index) => index + 1)
    };
    bands.push(band);
    selectedBandIndex = bands.length - 1;
    cancelBandPlacement();
    renderBands();
    markUnsaved();
}

// Cancel placement mode when the Escape key is pressed.
function handleBandKeydown(event) {
    if (event.key === "Escape" && addingBand) {
        cancelBandPlacement();
    }
}

// Initialize dropdowns, saving status, and band-editor interactions.
function initializeAnnotationPage() {
    document.querySelectorAll("select[data-field-name]").forEach(select => {
        select.dataset.previousValue = select.value;
        updateOtherInput(select);
        select.addEventListener("change", () => changeDropdown(select));
    });
    document.getElementById("gel_gel_type")
        ?.addEventListener("change", event => applyGelTypePreset(event.target));
    document.getElementById("gel_experiment_type")
        ?.addEventListener("change", updateBandNameOptions);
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

    const form = document.getElementById("annotation-form");
    form?.addEventListener("input", markUnsaved);
    form?.addEventListener("change", markUnsaved);
    form?.addEventListener("submit", () => { isSubmitting = true; });
    window.addEventListener("beforeunload", confirmUnsavedNavigation);
    if (document.getElementById("save-status")?.dataset.state === "saved") {
        showSavedStatus();
    }

    const bandImage = document.getElementById("band-image");
    if (!bandImage) {
        return;
    }
    renderBands();
    updateBandNameOptions();
    document.getElementById("add-band")
        .addEventListener("click", startBandPlacement);
    document.getElementById("cancel-band")
        .addEventListener("click", cancelBandPlacement);
    document.getElementById("band-marker-layer")
        .addEventListener("click", handlePictureClick);
    document.getElementById("band-image-wrapper")
        .addEventListener("pointermove", handlePicturePointerMove);
    document.getElementById("band-image-wrapper")
        .addEventListener("pointerup", finishBandDrag);
    document.getElementById("band-image-wrapper")
        .addEventListener("pointercancel", finishBandDrag);
    document.addEventListener("keydown", handleBandKeydown);
}

initializeAnnotationPage();
