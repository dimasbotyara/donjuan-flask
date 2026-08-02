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
    let editHistory = [];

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
    setupRangeInput("treeDensity", "treeDensityValue");
    setupRangeInput("undergrowthDensity", "undergrowthDensityValue");
    setupRangeInput("perimeterTreeDensity", "perimeterTreeDensityValue");
    setupRangeInput("vilTreeDensity", "vilTreeDensityValue");
    setupRangeInput("roadBranchiness", "roadBranchinessValue");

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
            params.camp_radius = parseInt($("#campRadius").value);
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

                // Edit mode only for Dungeon and Village
                const editable = currentSceneType === "Dungeon" || currentSceneType === "Village";
                editModeBtn.disabled = !editable;

                if (editMode) {
                    toggleEditMode(false);
                }
                editHistory = [];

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
        link.download = `donjuan_${currentSceneType.toLowerCase()}_${currentSeed}.png`;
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

    // ── Edit Mode ─────────────────────────────────────────────────
    function toggleEditMode(force) {
        editMode = force !== undefined ? force : !editMode;

        editModeBtn.classList.toggle("active", editMode);
        editModeBtn.textContent = editMode ? "✏️ Редактирование ВКЛ" : "✏️ Режим редактирования";
        editTools.classList.toggle("hidden", !editMode);
        editOverlay.classList.toggle("hidden", !editMode);
        undoBtn.disabled = !editMode || editHistory.length === 0;

        if (editMode) {
            setupEditOverlay();
            statusBar.textContent = "✏️ Режим редактирования · ЛКМ: клетка · ПКМ: дверь";
        } else {
            statusBar.textContent = "Режим просмотра";
        }
    }

    function setupEditOverlay() {
        if (!mapImage.naturalWidth) return;

        const rect = mapImage.getBoundingClientRect();
        editOverlay.width = mapImage.naturalWidth;
        editOverlay.height = mapImage.naturalHeight;
        editOverlay.style.width = rect.width + "px";
        editOverlay.style.height = rect.height + "px";
    }

    // ── Edit: click handler ───────────────────────────────────────
    editOverlay.addEventListener("click", async (e) => {
        if (!editMode || !currentSessionId) return;

        const coords = getGridCoords(e);
        if (!coords) return;

        try {
            const result = await apiPost("/api/edit/cell", {
                session_id: currentSessionId,
                cell_y: coords.y,
                cell_x: coords.x,
                action: "toggle_fill",
            });

            if (result.success) {
                editHistory.push({ type: "cell", ...coords });
                undoBtn.disabled = false;
                mapImage.src = result.image_url + "?t=" + Date.now();
                statusBar.textContent = `✏️ Клетка (${coords.y}, ${coords.x}) изменена`;
            }
        } catch (err) {
            console.error("Edit error:", err);
        }
    });

    editOverlay.addEventListener("contextmenu", async (e) => {
        e.preventDefault();
        if (!editMode || !currentSessionId) return;

        const coords = getGridCoords(e);
        if (!coords) return;

        const action = e.shiftKey ? "cycle_door" : "toggle_door";

        // Determine which edge — use quadrant of click within cell
        const edgeIndex = getEdgeIndex(e, coords);

        try {
            const result = await apiPost("/api/edit/wall", {
                session_id: currentSessionId,
                cell_y: coords.y,
                cell_x: coords.x,
                edge_index: edgeIndex,
                action: action,
            });

            if (result.success) {
                editHistory.push({ type: "wall", ...coords, edge: edgeIndex });
                undoBtn.disabled = false;
                mapImage.src = result.image_url + "?t=" + Date.now();

                const edge = result.edge;
                let msg = `✏️ Грань (${coords.y}, ${coords.x})[${edgeIndex}]: `;
                if (edge.has_door) {
                    msg += `дверь (${edge.door_kind})`;
                } else {
                    msg += "стена";
                }
                statusBar.textContent = msg;
            }
        } catch (err) {
            console.error("Edit error:", err);
        }
    });

    function getGridCoords(e) {
        const rect = editOverlay.getBoundingClientRect();
        const scaleX = editOverlay.width / rect.width;
        const scaleY = editOverlay.height / rect.height;
        const px = (e.clientX - rect.left) * scaleX;
        const py = (e.clientY - rect.top) * scaleY;

        // Determine tile size from image and grid dimensions
        // We need to get grid size from the session — for now, estimate from params
        const nRows = parseInt($("#nRows").value);
        const nCols = parseInt($("#nCols").value);
        const tileW = editOverlay.width / nCols;
        const tileH = editOverlay.height / nRows;

        const x = Math.floor(px / tileW);
        const y = Math.floor(py / tileH);

        if (x < 0 || x >= nCols || y < 0 || y >= nRows) return null;
        return { x, y };
    }

    function getEdgeIndex(e, coords) {
        const rect = editOverlay.getBoundingClientRect();
        const scaleX = editOverlay.width / rect.width;
        const scaleY = editOverlay.height / rect.height;
        const px = (e.clientX - rect.left) * scaleX;
        const py = (e.clientY - rect.top) * scaleY;

        const nRows = parseInt($("#nRows").value);
        const nCols = parseInt($("#nCols").value);
        const tileW = editOverlay.width / nCols;
        const tileH = editOverlay.height / nRows;

        // Position within the cell (0..1)
        const localX = (px - coords.x * tileW) / tileW;
        const localY = (py - coords.y * tileH) / tileH;

        // Determine closest edge using diagonal quadrants
        // top-left to bottom-right diagonal: localY = localX
        // top-right to bottom-left diagonal: localY = 1 - localX
        if (localY < localX && localY < 1 - localX) return 0; // top
        if (localX > localY && localX > 1 - localY) return 3; // right (edge index 3)
        if (localY > localX && localY > 1 - localX) return 2; // bottom
        return 1; // left (edge index 1)
    }

    // ── Undo ──────────────────────────────────────────────────────
    async function undo() {
        if (editHistory.length === 0) return;

        const lastAction = editHistory.pop();

        try {
            if (lastAction.type === "cell") {
                await apiPost("/api/edit/cell", {
                    session_id: currentSessionId,
                    cell_y: lastAction.y,
                    cell_x: lastAction.x,
                    action: "toggle_fill",
                });
            } else if (lastAction.type === "wall") {
                await apiPost("/api/edit/wall", {
                    session_id: currentSessionId,
                    cell_y: lastAction.y,
                    cell_x: lastAction.x,
                    edge_index: lastAction.edge,
                    action: "toggle_door",
                });
            }

            mapImage.src = `/static/temp/${currentSessionId}.png?t=` + Date.now();
            statusBar.textContent = "↩️ Отменено";
            undoBtn.disabled = editHistory.length === 0;
        } catch (err) {
            console.error("Undo error:", err);
        }
    }

    // ── Foundry Overlay Preview ───────────────────────────────────
    let overlayData = null;

    exportBtn.addEventListener("mouseenter", async () => {
        if (!currentSessionId) return;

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

        const scaleX = canvas.width / (parseInt($("#nCols").value) * overlayData.tile_size);
        const scaleY = canvas.height / (parseInt($("#nRows").value) * overlayData.tile_size);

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
        // Ctrl+E — Export
        if (e.ctrlKey && e.key === "e") {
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