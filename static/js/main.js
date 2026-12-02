/* ═══════════════════════════════════════════════════════════════
   DonJuan — Main JavaScript
   ═══════════════════════════════════════════════════════════════ */

(function () {
    "use strict";

    // ── State ─────────────────────────────────────────────────────
    let currentSessionId = null;
    let currentSeed = null;
    let currentSceneType = "Dungeon";
    let editMode = false;
    let undoDepth = 0;
    let generatedType = null;
    let generatedRows = 0;
    let generatedCols = 0;
    let editBusy = false;

    // ── DOM Elements ──────────────────────────────────────────────
    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => document.querySelectorAll(sel);

    const generateBtn = $("#generateBtn");
    const regenerateBtn = $("#regenerateBtn");
    const saveBtn = $("#saveBtn");
    const exportBtn = $("#exportBtn");
    const editModeBtn = $("#editModeBtn");
    const undoBtn = $("#undoBtn");

    const placeholder = $("#placeholder");
    const canvasWrapper = $("#canvasWrapper");
    const mapImage = $("#mapImage");
    const editOverlay = $("#editOverlay");
    const loadingOverlay = $("#loadingOverlay");
    const statusBar = $("#statusBar");
    const statsBar = $("#statsBar");
    const statsText = $("#statsText");
    const editTools = $("#editTools");

    const exportModal = $("#exportModal");
    const exportCancelBtn = $("#exportCancelBtn");
    const exportConfirmBtn = $("#exportConfirmBtn");
    const sceneNameInput = $("#sceneName");

    // ── Scene Type Switching ──────────────────────────────────────
    const sceneButtons = $$(".scene-btn");
    const settingsPanels = {
        Dungeon: $("#dungeonSettings"),
        Forest: $("#forestSettings"),
        Camp: $("#campSettings"),
        Village: $("#villageSettings"),
    };

    sceneButtons.forEach((btn) => {
        btn.addEventListener("click", () => {
            sceneButtons.forEach((b) => b.classList.remove("active"));
            btn.classList.add("active");
            currentSceneType = btn.dataset.type;
            updateVisibleSettings();
        });
    });

    function updateVisibleSettings() {
        // Hide all settings panels
        Object.values(settingsPanels).forEach((panel) => {
            if (panel) panel.classList.add("hidden");
        });

        // Show the one for current scene type
        const panel = settingsPanels[currentSceneType];
        if (panel) panel.classList.remove("hidden");

        // Dungeon-only controls
        $$(".dungeon-only").forEach((el) => {
            el.style.display = currentSceneType === "Dungeon" ? "" : "none";
        });

        // Update export default name
        const nameMap = {
            Dungeon: "DonJuan Подземелье",
            Forest: "DonJuan Лес",
            Camp: "DonJuan Лагерь",
            Village: "DonJuan Деревня",
        };
        sceneNameInput.value = nameMap[currentSceneType] || "DonJuan Сцена";
    }

    // ── Range Inputs Live Values ──────────────────────────────────
    function setupRangeInput(inputId, valueId, formatFn) {
        const input = document.getElementById(inputId);
        const display = document.getElementById(valueId);
        if (!input || !display) return;

        const update = () => {
            display.textContent = formatFn
                ? formatFn(input.value)
                : Math.round(parseFloat(input.value) * 100) + "%";
        };
        input.addEventListener("input", update);
        update();
    }

    setupRangeInput("doorProb", "doorProbValue");
    setupRangeInput("campRadius", "campRadiusValue");
    setupRangeInput("treeDensity", "treeDensityValue");
    setupRangeInput("undergrowthDensity", "undergrowthDensityValue");
    setupRangeInput("perimeterTreeDensity", "perimeterTreeDensityValue");
    setupRangeInput("vilTreeDensity", "vilTreeDensityValue");
    setupRangeInput("roadBranchiness", "roadBranchinessValue");

    // ── Dungeon renderer controls (mirrors the desktop GUI) ───────
    // Hex dungeons always use the simple renderer, and texture options only
    // apply to square, textured dungeons.
    const gridTypeSelect = $("#gridType");
    const renderStyleSelect = $("#renderStyle");
    const textureControls = $$("#dungeonSettings .checkbox-row input, #dungeonSettings #pack");

    function updateDungeonRenderControls() {
        const isHex = gridTypeSelect.value === "Hex";
        if (isHex) {
            renderStyleSelect.value = "Simple";
        }
        renderStyleSelect.disabled = isHex;
        const textured = !isHex && renderStyleSelect.value === "Textured";
        textureControls.forEach((el) => { el.disabled = !textured; });
    }

    gridTypeSelect.addEventListener("change", updateDungeonRenderControls);
    renderStyleSelect.addEventListener("change", updateDungeonRenderControls);
    updateDungeonRenderControls();

    // ── Collect Parameters ────────────────────────────────────────
    function getParams() {
        const seedInput = $("#seed");
        const seedVal = seedInput.value.trim();

        const params = {
            scene_type: currentSceneType,
            n_rows: parseInt($("#nRows").value),
            n_cols: parseInt($("#nCols").value),
            seed: seedVal ? parseInt(seedVal) : null,
        };

        if (currentSceneType === "Dungeon") {
            params.grid_type = $("#gridType").value;
            params.max_rooms = parseInt($("#maxRooms").value);
            params.min_size = parseInt($("#minSize").value);
            params.max_size = parseInt($("#maxSize").value);
            params.door_probability = parseFloat($("#doorProb").value);
            params.render_style = $("#renderStyle").value;
            params.pack = $("#pack").value;
            params.wall_shadows = $("#wallShadows").checked;
            params.torchlight = $("#torchlight").checked;
            params.moss_and_cracks = $("#mossCracks").checked;
            params.pillars = $("#pillars").checked;
            params.wall_lines = $("#wallLines").checked;
        } else if (currentSceneType === "Forest") {
            params.tree_density = parseFloat($("#treeDensity").value);
            params.undergrowth_density = parseFloat($("#undergrowthDensity").value);
            params.min_tree_spacing = parseInt($("#minTreeSpacing").value);
        } else if (currentSceneType === "Camp") {
            params.n_fires = parseInt($("#nFires").value);
            params.n_tents = parseInt($("#nTents").value);
            // CampRandomizer expects a fraction of the grid half-size.
            params.camp_radius = parseFloat($("#campRadius").value);
            params.perimeter_tree_density = parseFloat($("#perimeterTreeDensity").value);
        } else if (currentSceneType === "Village") {
            params.n_buildings = parseInt($("#nBuildings").value);
            params.min_building_size = parseInt($("#minBuildingSize").value);
            params.max_building_size = parseInt($("#maxBuildingSize").value);
            params.tree_density = parseFloat($("#vilTreeDensity").value);
            params.road_branchiness = parseFloat($("#roadBranchiness").value);
        }

        return params;
    }

    // ── API Calls ─────────────────────────────────────────────────
    async function apiPost(url, data) {
        const response = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data),
        });
        return response.json();
    }

    async function apiGet(url) {
        const response = await fetch(url);
        return response.json();
    }

    // ── Generate ──────────────────────────────────────────────────
    async function generate() {
        const params = getParams();

        // Show loading
        loadingOverlay.classList.remove("hidden");
        generateBtn.disabled = true;
        statusBar.textContent = "⏳ Генерация...";

        try {
            const result = await apiPost("/api/generate", params);

            if (result.success) {
                currentSessionId = result.session_id;
                currentSeed = result.seed;
                generatedType = params.scene_type;
                generatedRows = params.n_rows;
                generatedCols = params.n_cols;

                // Show image
                placeholder.classList.add("hidden");
                canvasWrapper.classList.remove("hidden");
                mapImage.src = result.image_url + "?t=" + Date.now();

                // Update status
                const stats = result.stats;
                let statsMsg = "";

                if (stats.scene_type === "Dungeon") {
                    statsMsg = `🏰 Комнат: ${stats.rooms} · Коридоров: ${stats.hallways}`;
                } else if (stats.scene_type === "Forest") {
                    statsMsg = `🌲 Деревьев: ${stats.trees} · Подлесок: ${stats.undergrowth}`;
                } else if (stats.scene_type === "Camp") {
                    statsMsg = `⛺ Костров: ${stats.fires} · Палаток: ${stats.tents} · Деревьев: ${stats.trees}`;
                } else if (stats.scene_type === "Village") {
                    statsMsg = `🏘️ Зданий: ${stats.buildings} · Дорог: ${stats.roads} · Деревьев: ${stats.trees}`;
                }

                statsMsg += ` · Сетка: ${stats.grid_size} · Сид: ${result.seed} · ${result.elapsed_ms} мс`;

                statusBar.textContent = statsMsg;
                statsBar.classList.remove("hidden");
                statsText.textContent = statsMsg;

                // Enable buttons
                regenerateBtn.disabled = false;
                saveBtn.disabled = false;
                exportBtn.disabled = false;

                // Edit mode for villages and square dungeons (both the
                // textured and the plain "Simple" renderer, like the desktop GUI)
                const editable = generatedType === "Village" ||
                    (generatedType === "Dungeon" && params.grid_type === "Square");
                editModeBtn.disabled = !editable;

                if (editMode) {
                    toggleEditMode(false);
                }
                undoDepth = 0;
                undoBtn.disabled = true;

                showToast("Карта сгенерирована!", "success");
            } else {
                statusBar.textContent = "❌ Ошибка: " + result.error;
                showToast("Ошибка: " + result.error, "error");
            }
        } catch (err) {
            statusBar.textContent = "❌ Ошибка соединения";
            showToast("Ошибка соединения с сервером", "error");
            console.error(err);
        } finally {
            loadingOverlay.classList.add("hidden");
            generateBtn.disabled = false;
        }
    }

    // ── Regenerate ────────────────────────────────────────────────
    function regenerate() {
        if (currentSeed !== null) {
            $("#seed").value = currentSeed;
        }
        generate();
    }

    // ── Save PNG ──────────────────────────────────────────────────
    function savePNG() {
        if (!currentSessionId) return;

        const link = document.createElement("a");
        link.href = `/api/download/${currentSessionId}.png`;
        link.download = `donjuan_${generatedType.toLowerCase()}_${currentSeed}.png`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);

        showToast("💾 Скачивание началось", "success");
    }

    // ── Export FoundryVTT ─────────────────────────────────────────
    function showExportModal() {
        if (!currentSessionId) return;
        exportModal.classList.remove("hidden");
    }

    function hideExportModal() {
        exportModal.classList.add("hidden");
    }

    async function doExport() {
        const sceneName = sceneNameInput.value.trim();
        if (!sceneName) {
            showToast("Введите название сцены", "error");
            return;
        }

        hideExportModal();
        statusBar.textContent = "📦 Экспорт...";

        try {
            const result = await apiPost("/api/export", {
                session_id: currentSessionId,
                scene_name: sceneName,
            });

            if (result.success) {
                // Download the zip
                const link = document.createElement("a");
                link.href = result.download_url;
                link.download = `${sceneName}.zip`;
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);

                statusBar.textContent = `📦 Экспорт «${sceneName}» завершён!`;
                showToast("📦 Экспорт FoundryVTT завершён!", "success");
            } else {
                statusBar.textContent = "❌ Ошибка экспорта: " + result.error;
                showToast("Ошибка: " + result.error, "error");
            }
        } catch (err) {
            statusBar.textContent = "❌ Ошибка соединения";
            showToast("Ошибка соединения", "error");
            console.error(err);
        }
    }

    // ── Edit Mode (one server-side snapshot per drag stroke) ──────
    const villageTool = $("#villageTool");
    const editTheme = $("#editTheme");
    let stroke = null;

    function toggleEditMode(force) {
        if (force !== false && editModeBtn.disabled) return;
        editMode = force !== undefined ? force : !editMode;
        stroke = null;
        editModeBtn.classList.toggle("active", editMode);
        editModeBtn.textContent = editMode ? "✏️ Редактирование ВКЛ" : "✏️ Режим редактирования";
        editTools.classList.toggle("hidden", !editMode);
        editOverlay.classList.toggle("hidden", !editMode);
        $("#villageToolRow").hidden = generatedType !== "Village";
        $("#editHint").textContent = generatedType === "Village"
            ? "Выберите инструмент · перетаскивайте для рисования · инструмент «Дверь» меняет её тип"
            : "ЛКМ / перетаскивание — рисовать · Shift+клик или ПКМ — дверь · Alt+клик — тема";
        undoBtn.disabled = !editMode || undoDepth === 0;
        if (editMode) {
            setupEditOverlay();
            editOverlay.getContext("2d").clearRect(0, 0, editOverlay.width, editOverlay.height);
            overlayData = null;
        }
        statusBar.textContent = editMode ? "✏️ Режим редактирования" : "Режим просмотра";
    }

    function setupEditOverlay() {
        if (!mapImage.naturalWidth) return;
        const rect = mapImage.getBoundingClientRect();
        editOverlay.width = mapImage.naturalWidth;
        editOverlay.height = mapImage.naturalHeight;
        editOverlay.style.width = rect.width + "px";
        editOverlay.style.height = rect.height + "px";
    }

    function position(e) {
        const rect = editOverlay.getBoundingClientRect();
        const fx = (e.clientX - rect.left) / rect.width * generatedCols;
        const fy = (e.clientY - rect.top) / rect.height * generatedRows;
        if (fx < 0 || fx >= generatedCols || fy < 0 || fy >= generatedRows) return null;
        return {row: Math.floor(fy), col: Math.floor(fx), x: fx % 1, y: fy % 1};
    }

    function edgeIndex(pos) {
        const distances = [pos.y, pos.x, 1 - pos.y, 1 - pos.x];
        return distances.indexOf(Math.min(...distances)); // top, left, bottom, right
    }

    async function sendEdit(payload) {
        if (editBusy) return;
        editBusy = true;
        try {
            const result = await apiPost("/api/edit/action", {session_id: currentSessionId, ...payload});
            if (!result.success) throw new Error(result.error);
            undoDepth = result.undo_depth;
            undoBtn.disabled = undoDepth === 0;
            mapImage.src = result.image_url + "?t=" + Date.now();
            statusBar.textContent = "✏️ Изменение сохранено · Ctrl+Z — отменить";
        } catch (err) {
            showToast("Ошибка редактирования: " + err.message, "error");
        } finally {
            editBusy = false;
        }
    }

    editOverlay.addEventListener("pointerdown", (e) => {
        if (!editMode || !currentSessionId || editBusy || e.button !== 0) return;
        const pos = position(e);
        if (!pos) return;
        if (generatedType === "Village" && villageTool.value === "door" ||
                generatedType === "Dungeon" && e.shiftKey) {
            sendEdit({action: "door", row: pos.row, col: pos.col, edge_index: edgeIndex(pos)});
        } else if (generatedType === "Dungeon" && e.altKey) {
            sendEdit({action: "theme", row: pos.row, col: pos.col, theme: editTheme.value});
        } else {
            stroke = {cells: [[pos.row, pos.col]], last: `${pos.row},${pos.col}`};
            editOverlay.setPointerCapture(e.pointerId);
        }
        e.preventDefault();
    });

    editOverlay.addEventListener("pointermove", (e) => {
        if (!stroke) return;
        const pos = position(e);
        if (!pos) return;
        const key = `${pos.row},${pos.col}`;
        if (key !== stroke.last) {
            stroke.cells.push([pos.row, pos.col]);
            stroke.last = key;
        }
    });

    function finishStroke() {
        if (!stroke) return;
        const cells = stroke.cells;
        stroke = null;
        sendEdit({action: "paint", cells, tool: generatedType === "Village" ? villageTool.value : null,
                  theme: editTheme.value});
    }
    editOverlay.addEventListener("pointerup", finishStroke);
    editOverlay.addEventListener("pointercancel", () => { stroke = null; });
    editOverlay.addEventListener("contextmenu", (e) => {
        e.preventDefault();
        if (!editMode || generatedType !== "Dungeon") return;
        const pos = position(e);
        if (pos) sendEdit({action: "door", row: pos.row, col: pos.col, edge_index: edgeIndex(pos)});
    });

    async function undo() {
        if (!editMode || !undoDepth || editBusy) return;
        editBusy = true;
        try {
            const result = await apiPost("/api/edit/undo", {session_id: currentSessionId});
            if (!result.success) throw new Error(result.error);
            undoDepth = result.undo_depth;
            undoBtn.disabled = undoDepth === 0;
            mapImage.src = result.image_url + "?t=" + Date.now();
            statusBar.textContent = "↩️ Отменено";
        } catch (err) {
            showToast("Ошибка отмены: " + err.message, "error");
        } finally {
            editBusy = false;
        }
    }

    // ── Foundry Overlay Preview ───────────────────────────────────
    let overlayData = null;

    exportBtn.addEventListener("mouseenter", async () => {
        if (!currentSessionId || editMode) return;

        try {
            overlayData = await apiGet(`/api/overlay/${currentSessionId}`);
            drawOverlay();
        } catch (err) {
            console.error("Overlay error:", err);
        }
    });

    exportBtn.addEventListener("mouseleave", () => {
        clearOverlay();
    });

    function drawOverlay() {
        if (!overlayData || !mapImage.naturalWidth) return;

        const canvas = editOverlay;
        canvas.classList.remove("hidden");
        canvas.width = mapImage.naturalWidth;
        canvas.height = mapImage.naturalHeight;

        const rect = mapImage.getBoundingClientRect();
        canvas.style.width = rect.width + "px";
        canvas.style.height = rect.height + "px";

        const ctx = canvas.getContext("2d");
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        const scaleX = canvas.width / (generatedCols * overlayData.tile_size);
        const scaleY = canvas.height / (generatedRows * overlayData.tile_size);

        // Draw walls
        for (const wall of overlayData.walls) {
            const [x1, y1, x2, y2] = wall.c;
            const style = getWallStyle(wall);

            ctx.beginPath();
            ctx.moveTo(x1 * scaleX, y1 * scaleY);
            ctx.lineTo(x2 * scaleX, y2 * scaleY);
            ctx.strokeStyle = style.color;
            ctx.lineWidth = style.width;
            ctx.globalAlpha = 0.85;
            ctx.lineCap = "round";
            ctx.stroke();
        }

        // Draw lights
        ctx.globalAlpha = 0.5;
        for (const light of overlayData.lights) {
            ctx.beginPath();
            ctx.arc(
                light.x * scaleX,
                light.y * scaleY,
                overlayData.tile_size * 0.28 * scaleX,
                0,
                Math.PI * 2
            );
            ctx.fillStyle = "#ff9933";
            ctx.fill();
        }

        ctx.globalAlpha = 1.0;
    }

    function clearOverlay() {
        if (editMode) return; // Don't clear if in edit mode

        const canvas = editOverlay;
        const ctx = canvas.getContext("2d");
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        canvas.classList.add("hidden");
        overlayData = null;
    }

    function getWallStyle(wall) {
        const flags = (wall.flags || {}).donjuan || {};
        const doorKind = flags.door_kind;
        const wallKind = flags.wall_kind || "solid";

        if (doorKind === "locked") return { color: "#ffb86c", width: 2.6 };
        if (doorKind === "secret") return { color: "#ff79c6", width: 2.6 };
        if (wall.door === 1 || wall.door === 2) return { color: "#6699ff", width: 2.5 };
        if (wallKind === "movement") return { color: "#4dd0a8", width: 2.0 };
        if (wallKind === "sight") return { color: "#c792ea", width: 2.0 };
        if (wallKind === "dense") return { color: "#8fbf5f", width: 2.1 };
        return { color: "#ffffaa", width: 1.5 };
    }

    // ── Toast Notifications ───────────────────────────────────────
    function showToast(message, type = "info") {
        let container = document.querySelector(".toast-container");
        if (!container) {
            container = document.createElement("div");
            container.className = "toast-container";
            document.body.appendChild(container);
        }

        const toast = document.createElement("div");
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            if (toast.parentNode) toast.remove();
        }, 3000);
    }

    // ── Keyboard Shortcuts ────────────────────────────────────────
    document.addEventListener("keydown", (e) => {
        // Ctrl+G — Generate
        if (e.ctrlKey && e.key === "g") {
            e.preventDefault();
            generate();
        }
        // Ctrl+R — Regenerate
        if (e.ctrlKey && e.key === "r") {
            e.preventDefault();
            regenerate();
        }
        // Ctrl+S — Save
        if (e.ctrlKey && e.key === "s") {
            e.preventDefault();
            savePNG();
        }
        // Ctrl+Shift+E — toggle edit mode (matches the desktop GUI)
        if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "e") {
            e.preventDefault();
            toggleEditMode();
            return;
        }
        // Ctrl+E — Export
        if (e.ctrlKey && !e.shiftKey && e.key.toLowerCase() === "e") {
            e.preventDefault();
            showExportModal();
        }
        // Ctrl+Z — Undo
        if (e.ctrlKey && e.key === "z") {
            e.preventDefault();
            undo();
        }
        // Escape — close modal or exit edit mode
        if (e.key === "Escape") {
            if (!exportModal.classList.contains("hidden")) {
                hideExportModal();
            } else if (editMode) {
                toggleEditMode(false);
            }
        }
    });

    // ── Image resize observer ─────────────────────────────────────
    const resizeObserver = new ResizeObserver(() => {
        if (editMode) setupEditOverlay();
    });
    resizeObserver.observe(mapImage);

    // ── Wire up buttons ───────────────────────────────────────────
    generateBtn.addEventListener("click", generate);
    regenerateBtn.addEventListener("click", regenerate);
    saveBtn.addEventListener("click", savePNG);
    exportBtn.addEventListener("click", showExportModal);
    editModeBtn.addEventListener("click", () => toggleEditMode());
    undoBtn.addEventListener("click", undo);
    exportCancelBtn.addEventListener("click", hideExportModal);
    exportConfirmBtn.addEventListener("click", doExport);

    // Close modal on overlay click
    exportModal.addEventListener("click", (e) => {
        if (e.target === exportModal) hideExportModal();
    });

    // ── Init ──────────────────────────────────────────────────────
    updateVisibleSettings();
})();