// @ts-check

/**
 * @typedef {Object} CalendarEvent
 * @property {string} id
 * @property {string} title
 * @property {string} start
 * @property {string} end
 * @property {string} [source]
 * @property {string | null} [oficina] Só nos vencimentos.
 * @property {string} [owner_trigram]
 * @property {string} [owner_user_id]
 * @property {string} [event_type_id]
 * @property {string} [backgroundColor]
 * @property {string} [notes]
 * @property {boolean} [can_edit]
 * @property {boolean} [can_delete]
 */

/**
 * @typedef {Object} CalendarEventType
 * @property {string} id
 * @property {string} name
 */

/**
 * @typedef {Object} CalendarState
 * @property {Date} currentDate
 * @property {"month"|"week"|"day"|"year"} view
 * @property {CalendarEvent[]} events
 * @property {CalendarEventType[]} eventTypes
 * @property {any[]} users
 */

/** @type {CalendarState} */
const calendarState = {
    currentDate: new Date(),
    view: "month",
    events: [],
    eventTypes: [],
    users: [],
};

/**
 * @param {Date|string|number} date
 * @returns {Date}
 */
function startOfDay(date) {
    const value = new Date(date);
    value.setHours(0, 0, 0, 0);
    return value;
}

/**
 * @param {Date|string|number} date
 * @param {number} days
 * @returns {Date}
 */
function addDays(date, days) {
    const value = new Date(date);
    value.setDate(value.getDate() + days);
    return value;
}

/**
 * @param {Date|string|number} date
 * @param {number} months
 * @returns {Date}
 */
function addMonths(date, months) {
    const value = new Date(date);
    const day = value.getDate();
    value.setMonth(value.getMonth() + months);
    // 31/01 mais um mês daria 03/03: fica no último dia de fevereiro.
    if (value.getDate() !== day) value.setDate(0);
    return value;
}

/**
 * @param {Date} date
 * @returns {string}
 */
function formatDateKey(date) {
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

/**
 * @param {Date|string|number} date
 * @returns {string}
 */
function toInputDateTime(date) {
    const value = new Date(date);
    value.setMinutes(value.getMinutes() - value.getTimezoneOffset());
    return value.toISOString().slice(0, 16);
}

/**
 * @param {string} value
 * @returns {string}
 */
function fromInputDateTime(value) {
    return new Date(value).toISOString();
}

/**
 * @returns {any}
 */
function currentUser() {
    try {
        return JSON.parse(localStorage.getItem("saa29_user") || "{}");
    } catch (e) {
        return {};
    }
}

/**
 * @returns {boolean}
 */
function isPrivilegedUser() {
    const role = (currentUser().funcao || "").toUpperCase();
    return role === "ADMINISTRADOR" || role === "ENCARREGADO";
}

/**
 * @returns {{start: Date, end: Date}}
 */
function getRange() {
    const base = startOfDay(calendarState.currentDate);
    if (calendarState.view === "day") {
        return { start: base, end: addDays(base, 1) };
    }
    if (calendarState.view === "week") {
        const start = addDays(base, -base.getDay());
        return { start, end: addDays(start, 7) };
    }
    if (calendarState.view === "year") {
        const start = new Date(base.getFullYear(), 0, 1);
        return { start, end: new Date(base.getFullYear() + 1, 0, 1) };
    }
    const start = new Date(base.getFullYear(), base.getMonth(), 1);
    return { start, end: new Date(base.getFullYear(), base.getMonth() + 1, 1) };
}

/**
 * Dias mostrados na grade. O mês completa a primeira e a última semana com os
 * dias vizinhos; as demais visões mostram só o próprio período.
 * @returns {{start: Date, end: Date}}
 */
function getVisibleRange() {
    const { start, end } = getRange();
    if (calendarState.view !== "month") return { start, end };
    return { start: addDays(start, -start.getDay()), end: addDays(end, (7 - end.getDay()) % 7) };
}

/** Só a consulta mais recente desenha a tela: a anterior pode chegar depois. */
let calendarRequest = 0;

/**
 * @returns {Promise<void>}
 */
async function loadCalendarData() {
    const request = ++calendarRequest;
    const { start, end } = getVisibleRange();
    const params = new URLSearchParams({
        start_date: start.toISOString(),
        end_date: end.toISOString(),
    });
    /** @type {CalendarEvent[] | null} */
    let events = null;
    try {
        // @ts-ignore (Assuming apiFetch is globally available)
        events = await apiFetch(`/api/v1/calendario/eventos?${params.toString()}`);
    } catch (e) {
        // apiFetch já notificou o erro.
    }
    if (request !== calendarRequest) return;
    calendarState.events = events || [];
    renderCalendar();
    if (!events) showLoadError();
}

/**
 * Troca a grade por um aviso, para a falha não parecer um período sem eventos.
 * @returns {void}
 */
function showLoadError() {
    const grid = document.getElementById("calendar-grid");
    if (!grid) return;
    grid.className = "calendar-grid calendar-grid-list";
    const aviso = document.createElement("div");
    aviso.className = "calendar-empty";
    aviso.textContent = "Não foi possível carregar os eventos. Atualize a página para tentar de novo.";
    grid.replaceChildren(aviso);
}

/**
 * Tipos de evento e militares do formulário.
 * @returns {Promise<void>}
 */
async function loadSupportData() {
    try {
        [calendarState.eventTypes, calendarState.users] = await Promise.all([
            // @ts-ignore
            apiFetch("/api/v1/calendario/tipos"),
            // @ts-ignore
            apiFetch("/auth/usuarios"),
        ]);
    } catch (e) {
        // apiFetch já notificou o erro. O Calendário segue para consulta.
    }
}

/**
 * @returns {Set<string>}
 */
function activeSources() {
    return new Set(
        Array.from(document.querySelectorAll(".calendar-source-filter:checked"))
            /** @param {any} input */
            .map((input) => input.value)
    );
}

/**
 * @returns {CalendarEvent[]}
 */
function visibleEvents() {
    const sources = activeSources();
    return calendarState.events.filter((event) => sources.has(event.source || "calendario"));
}

/**
 * @returns {void}
 */
function renderCalendar() {
    const grid = document.getElementById("calendar-grid");
    const title = document.getElementById("calendar-title");
    const rangeLabel = document.getElementById("calendar-range-label");
    if (!grid || !title || !rangeLabel) return;

    const { start, end } = getRange();
    rangeLabel.textContent = `${start.toLocaleDateString("pt-BR")} - ${addDays(end, -1).toLocaleDateString("pt-BR")}`;
    title.textContent = buildTitle();

    if (calendarState.view === "year") renderYear(grid);
    else if (calendarState.view === "day") renderDay(grid);
    else renderDaysGrid(grid);
}

/**
 * @returns {string}
 */
function buildTitle() {
    const date = calendarState.currentDate;
    if (calendarState.view === "year") return String(date.getFullYear());
    if (calendarState.view === "day") return date.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" });
    if (calendarState.view === "week") return "Semana Operacional";
    return date.toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
}

/**
 * @param {HTMLElement} grid
 * @returns {void}
 */
function renderDaysGrid(grid) {
    const { start, end } = getVisibleRange();
    /** @type {Date[]} */
    const days = [];
    for (let day = start; day < end; day = addDays(day, 1)) days.push(day);

    grid.className = "calendar-grid calendar-grid-days";
    grid.innerHTML = "";
    ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"].forEach((label) => {
        const header = document.createElement("div");
        header.className = "calendar-day-header";
        header.textContent = label;
        grid.appendChild(header);
    });

    const events = visibleEvents();
    days.forEach((day) => {
        const cell = document.createElement("button");
        cell.type = "button";
        cell.className = "calendar-day-cell";
        if (day.getMonth() !== calendarState.currentDate.getMonth() && calendarState.view === "month") {
            cell.classList.add("is-muted");
        }
        cell.dataset.date = day.toISOString();

        const number = document.createElement("span");
        number.className = "calendar-day-number";
        number.textContent = String(day.getDate());
        cell.appendChild(number);

        const dayEvents = eventsForDay(events, day);
        dayEvents.slice(0, 4).forEach((event) => {
            cell.appendChild(renderEventChip(event));
        });
        if (dayEvents.length > 4) cell.appendChild(renderMoreChip(day, dayEvents.length - 4));

        cell.addEventListener("click", () => openCreateModal(day));
        grid.appendChild(cell);
    });
}

/**
 * @param {HTMLElement} grid
 * @returns {void}
 */
function renderDay(grid) {
    grid.className = "calendar-grid calendar-grid-list";
    grid.innerHTML = "";
    const events = eventsForDay(visibleEvents(), calendarState.currentDate);
    if (events.length === 0) {
        const empty = document.createElement("div");
        empty.className = "calendar-empty";
        empty.textContent = "Sem eventos para o dia selecionado.";
        grid.appendChild(empty);
        return;
    }
    events.forEach((event) => grid.appendChild(renderEventRow(event)));
}

/**
 * @param {HTMLElement} grid
 * @returns {void}
 */
function renderYear(grid) {
    grid.className = "calendar-grid calendar-grid-year";
    grid.innerHTML = "";
    const events = visibleEvents();
    for (let month = 0; month < 12; month += 1) {
        const monthBox = document.createElement("button");
        monthBox.type = "button";
        monthBox.className = "calendar-month-box";
        const date = new Date(calendarState.currentDate.getFullYear(), month, 1);
        const total = eventsBetween(events, date, addMonths(date, 1)).length;
        monthBox.innerHTML = `<strong>${date.toLocaleDateString("pt-BR", { month: "short" })}</strong><span>${total} ${total === 1 ? "evento" : "eventos"}</span>`;
        monthBox.addEventListener("click", () => {
            calendarState.currentDate = date;
            // @ts-ignore
            setView("month");
        });
        grid.appendChild(monthBox);
    }
}

/**
 * @param {CalendarEvent[]} events
 * @param {Date} day
 * @returns {CalendarEvent[]}
 */
function eventsForDay(events, day) {
    const dayStart = startOfDay(day);
    return eventsBetween(events, dayStart, addDays(dayStart, 1));
}

/**
 * Eventos que tocam o período, inclusive os que começam antes e terminam depois.
 * @param {CalendarEvent[]} events
 * @param {Date} start
 * @param {Date} end - Não incluído.
 * @returns {CalendarEvent[]}
 */
function eventsBetween(events, start, end) {
    return events.filter((event) => new Date(event.start) < end && new Date(event.end) >= start);
}

/**
 * @param {CalendarEvent} event
 * @returns {string} "ELT · Venc. 5902 ELT CRI", para quem vê mais de uma oficina.
 */
function tituloDoVencimento(event) {
    return Oficinas.mostrarEtiquetas("VENCIMENTOS") ? `${event.oficina} · ${event.title}` : event.title;
}

/**
 * Texto do evento. O vencimento é da aeronave: não tem militar.
 * @param {CalendarEvent} event
 * @returns {string}
 */
function eventLabel(event) {
    if (event.source === "vencimento") return tituloDoVencimento(event);
    return `[ ${event.owner_trigram || "---"} ] ${event.title}`;
}

/**
 * Botão "+N" que abre o dia inteiro quando os eventos não cabem na célula.
 * @param {Date} day
 * @param {number} hidden
 * @returns {HTMLButtonElement}
 */
function renderMoreChip(day, hidden) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "calendar-more-chip";
    chip.textContent = `+${hidden} no dia`;
    chip.addEventListener("click", (e) => {
        e.stopPropagation();
        calendarState.currentDate = day;
        setView("day");
    });
    return chip;
}

/**
 * @param {CalendarEvent} event
 * @returns {HTMLButtonElement}
 */
function renderEventChip(event) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = `calendar-event-chip source-${event.source || "calendario"}`;
    chip.style.borderLeftColor = event.backgroundColor || "var(--primary-color)";
    chip.textContent = eventLabel(event);
    if (event.source === "vencimento") chip.title = [tituloDoVencimento(event), event.notes].filter(Boolean).join(": ");
    chip.addEventListener("click", (e) => {
        e.stopPropagation();
        openEditModal(event);
    });
    return chip;
}

/**
 * @param {CalendarEvent} event
 * @returns {HTMLButtonElement}
 */
function renderEventRow(event) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = `calendar-event-row source-${event.source || "calendario"}`;
    row.style.borderLeftColor = event.backgroundColor || "var(--primary-color)";
    // @ts-ignore (Assuming escapeHtml is globally available)
    row.innerHTML = `
        <span>${event.source === "vencimento" || event.source === "inspecao" ? "Dia todo" : new Date(event.start).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</span>
        <strong>${escapeHtml(eventLabel(event))}</strong>
        <small>${escapeHtml(event.notes || "")}</small>
    `;
    row.addEventListener("click", () => openEditModal(event));
    return row;
}

/**
 * @param {"month"|"week"|"day"|"year"} view
 * @returns {void}
 */
function setView(view) {
    calendarState.view = view;
    document.querySelectorAll(".calendar-view-btn").forEach((btn) => {
        // @ts-ignore
        btn.classList.toggle("is-active", btn.dataset.view === view);
    });
    loadCalendarData();
}

/**
 * @param {number} direction
 * @returns {void}
 */
function movePeriod(direction) {
    if (calendarState.view === "day") calendarState.currentDate = addDays(calendarState.currentDate, direction);
    else if (calendarState.view === "week") calendarState.currentDate = addDays(calendarState.currentDate, direction * 7);
    else if (calendarState.view === "year") calendarState.currentDate = new Date(calendarState.currentDate.getFullYear() + direction, 0, 1);
    else calendarState.currentDate = addMonths(calendarState.currentDate, direction);
    loadCalendarData();
}

/**
 * @returns {void}
 */
function fillSelects() {
    const typeSelect = document.getElementById("calendar-event-type");
    const ownerSelect = document.getElementById("calendar-owner");
    if (!typeSelect || !ownerSelect) return;
    const user = currentUser();
    const canSelectOwner = isPrivilegedUser();

    typeSelect.innerHTML = "";
    calendarState.eventTypes.forEach((type) => {
        const option = document.createElement("option");
        option.value = type.id;
        option.textContent = type.name;
        typeSelect.appendChild(option);
    });

    ownerSelect.innerHTML = "";
    calendarState.users
        .filter((item) => item.ativo && (canSelectOwner || item.id === user.id))
        .forEach((item) => {
            const option = document.createElement("option");
            option.value = item.id;
            option.textContent = `[ ${item.trigrama || "---"} ] ${item.posto} ${item.nome}`;
            ownerSelect.appendChild(option);
        });
    // @ts-ignore
    ownerSelect.disabled = !canSelectOwner;
}

/**
 * Escolhe um valor no campo. Tipo ou militar desativado não está na lista:
 * entra só para este evento, para que ele continue editável.
 * @param {HTMLElement | null} select
 * @param {string} value
 * @param {string} label
 * @returns {void}
 */
function selectValue(select, value, label) {
    if (!(select instanceof HTMLSelectElement)) return;
    if (value && !Array.from(select.options).some((option) => option.value === value)) {
        select.add(new Option(`${label} (inativo)`, value));
    }
    select.value = value;
}

/**
 * @param {Date|string|number} date
 * @returns {void}
 */
function openCreateModal(date) {
    fillSelects();
    const titleEl = document.getElementById("calendar-modal-title");
    const eventIdEl = document.getElementById("calendar-event-id");
    const ownerEl = document.getElementById("calendar-owner");
    const startEl = document.getElementById("calendar-start");
    const endEl = document.getElementById("calendar-end");
    const notesEl = document.getElementById("calendar-notes");
    const deleteBtnEl = document.getElementById("calendar-delete-btn");

    if (titleEl) titleEl.textContent = "Novo Evento";
    // @ts-ignore
    if (eventIdEl) eventIdEl.value = "";
    const user = currentUser();
    // @ts-ignore
    if (ownerEl) ownerEl.value = user.id || "";
    const start = new Date(date);
    start.setHours(8, 0, 0, 0);
    const end = new Date(date);
    end.setHours(17, 0, 0, 0);
    // @ts-ignore
    if (startEl) startEl.value = toInputDateTime(start);
    // @ts-ignore
    if (endEl) endEl.value = toInputDateTime(end);
    // @ts-ignore
    if (notesEl) notesEl.value = "";
    if (deleteBtnEl) deleteBtnEl.style.display = "none";
    setFormEnabled(true);
    showModal();
}

/**
 * @param {CalendarEvent} event
 * @returns {void}
 */
function openEditModal(event) {
    if (event.source === "vencimento") {
        window.location.href = `/vencimentos?aeronave=${encodeURIComponent(event.title.split(" ")[1])}`;
        return;
    }
    if ((event.source || "calendario") !== "calendario" || !event.can_edit) {
        // @ts-ignore
        showToast("Evento somente para consulta.", "info");
        return;
    }
    fillSelects();
    const titleEl = document.getElementById("calendar-modal-title");
    const eventIdEl = document.getElementById("calendar-event-id");
    const typeEl = document.getElementById("calendar-event-type");
    const ownerEl = document.getElementById("calendar-owner");
    const startEl = document.getElementById("calendar-start");
    const endEl = document.getElementById("calendar-end");
    const notesEl = document.getElementById("calendar-notes");
    const deleteBtnEl = document.getElementById("calendar-delete-btn");

    if (titleEl) titleEl.textContent = "Editar Evento";
    // @ts-ignore
    if (eventIdEl) eventIdEl.value = event.id;
    selectValue(typeEl, event.event_type_id || "", event.title);
    selectValue(ownerEl, event.owner_user_id || "", `[ ${event.owner_trigram || "---"} ]`);
    // @ts-ignore
    if (startEl) startEl.value = toInputDateTime(event.start);
    // @ts-ignore
    if (endEl) endEl.value = toInputDateTime(event.end);
    // @ts-ignore
    if (notesEl) notesEl.value = event.notes || "";
    if (deleteBtnEl) deleteBtnEl.style.display = event.can_delete ? "inline-flex" : "none";
    setFormEnabled(true);
    showModal();
}

/**
 * @param {boolean} enabled
 * @returns {void}
 */
function setFormEnabled(enabled) {
    document.querySelectorAll("#calendar-event-form input, #calendar-event-form select, #calendar-event-form textarea, #calendar-save-btn").forEach((el) => {
        // @ts-ignore
        if (el.id !== "calendar-owner" || isPrivilegedUser()) el.disabled = !enabled;
    });
}

/**
 * @returns {void}
 */
function showModal() {
    const modal = document.getElementById("calendar-event-modal");
    if (modal) modal.hidden = false;
}

/**
 * @returns {void}
 */
function closeModal() {
    const modal = document.getElementById("calendar-event-modal");
    if (modal) modal.hidden = true;
    const form = document.getElementById("calendar-event-form");
    // @ts-ignore
    if (form) form.reset();
}

/**
 * Envia a gravação com os botões travados, para um clique repetido não criar
 * dois eventos. Se falhar, a janela continua aberta com o que foi digitado.
 * @param {string} url
 * @param {{method: string, body?: any}} options
 * @param {string} message
 * @returns {Promise<void>}
 */
async function submitChange(url, options, message) {
    const buttons = document.querySelectorAll("#calendar-save-btn, #calendar-delete-btn");
    // @ts-ignore
    buttons.forEach((button) => { button.disabled = true; });
    try {
        // @ts-ignore
        await apiFetch(url, options);
    } catch (e) {
        return; // apiFetch já notificou o erro.
    } finally {
        // @ts-ignore
        buttons.forEach((button) => { button.disabled = false; });
    }
    // @ts-ignore
    showToast(message, "success");
    closeModal();
    await loadCalendarData();
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function saveEvent(e) {
    e.preventDefault();
    const idEl = document.getElementById("calendar-event-id");
    // @ts-ignore
    const id = idEl ? idEl.value : "";
    const ownerEl = document.getElementById("calendar-owner");
    const typeEl = document.getElementById("calendar-event-type");
    const startEl = document.getElementById("calendar-start");
    const endEl = document.getElementById("calendar-end");
    const notesEl = document.getElementById("calendar-notes");

    const payload = {
        // @ts-ignore
        owner_user_id: ownerEl ? ownerEl.value : "",
        // @ts-ignore
        event_type_id: typeEl ? typeEl.value : "",
        // @ts-ignore
        start_date: fromInputDateTime(startEl ? startEl.value : ""),
        // @ts-ignore
        end_date: fromInputDateTime(endEl ? endEl.value : ""),
        // @ts-ignore
        notes: (notesEl && notesEl.value) ? notesEl.value : null,
    };
    if (payload.end_date < payload.start_date) {
        // @ts-ignore
        showToast("O fim não pode ser anterior ao início.", "error");
        return;
    }
    const url = id ? `/api/v1/calendario/eventos/${id}` : "/api/v1/calendario/eventos";
    await submitChange(url, { method: id ? "PUT" : "POST", body: payload }, "Evento salvo.");
}

/**
 * @returns {Promise<void>}
 */
async function deleteEvent() {
    const idEl = document.getElementById("calendar-event-id");
    // @ts-ignore
    const id = idEl ? idEl.value : "";
    if (!id || !confirm("Excluir este evento?")) return;
    await submitChange(`/api/v1/calendario/eventos/${id}`, { method: "DELETE" }, "Evento excluído.");
}

document.addEventListener("DOMContentLoaded", async () => {
    if (!document.getElementById("calendar-grid")) return;
    document.querySelectorAll(".calendar-view-btn").forEach((btn) => btn.addEventListener("click", () => {
        // @ts-ignore
        setView(btn.dataset.view)
    }));
    document.querySelectorAll(".calendar-source-filter").forEach((input) => input.addEventListener("change", renderCalendar));
    document.getElementById("calendar-prev-btn")?.addEventListener("click", () => movePeriod(-1));
    document.getElementById("calendar-next-btn")?.addEventListener("click", () => movePeriod(1));
    document.getElementById("calendar-today-btn")?.addEventListener("click", () => {
        calendarState.currentDate = new Date();
        loadCalendarData();
    });
    document.getElementById("calendar-new-btn")?.addEventListener("click", () => openCreateModal(calendarState.currentDate));
    document.getElementById("calendar-event-form")?.addEventListener("submit", saveEvent);
    document.getElementById("calendar-delete-btn")?.addEventListener("click", deleteEvent);
    document.getElementById("calendar-cancel-btn")?.addEventListener("click", closeModal);
    document.getElementById("calendar-modal-close")?.addEventListener("click", closeModal);
    await loadSupportData();
    await loadCalendarData();
});
