function formatVnd(value) {
    return Math.round(value).toLocaleString("vi-VN") + " VNĐ";
}

function getBookedSlots(form) {
    try {
        return JSON.parse(form.dataset.bookedSlots || "[]");
    } catch (e) {
        return [];
    }
}

function hasSlotOverlap(startDt, endDt, bookedSlots) {
    for (const slot of bookedSlots) {
        const busyStart = new Date(slot.start_iso);
        const busyEnd = new Date(slot.end_iso);
        if (busyStart < endDt && busyEnd > startDt) {
            return slot;
        }
    }
    return null;
}

function pad2(num) {
    return String(num).padStart(2, "0");
}

function formatLocalIso(dt) {
    return (
        dt.getFullYear() +
        "-" +
        pad2(dt.getMonth() + 1) +
        "-" +
        pad2(dt.getDate()) +
        "T" +
        pad2(dt.getHours()) +
        ":" +
        pad2(dt.getMinutes())
    );
}

function handleSlotClick(slotStart, slotEnd, startInput, endInput, datePart) {
    const selStart = startInput.value ? new Date(startInput.value) : null;
    const selEnd = endInput.value ? new Date(endInput.value) : null;
    const sameDate = startInput.value && startInput.value.slice(0, 10) === datePart;
    const isHourAligned = Boolean(
        sameDate &&
        selStart &&
        selEnd &&
        selEnd > selStart &&
        selStart.getMinutes() === 0 &&
        selEnd.getMinutes() === 0
    );

    if (isHourAligned) {
        const currentSpanMs = selEnd.getTime() - selStart.getTime();
        if (slotStart.getTime() === selEnd.getTime()) {
            endInput.value = formatLocalIso(slotEnd);
            updateBookingEstimate();
            return;
        }
        if (slotEnd.getTime() === selStart.getTime()) {
            startInput.value = formatLocalIso(slotStart);
            updateBookingEstimate();
            return;
        }
        if (currentSpanMs > 3600000 && slotEnd.getTime() === selEnd.getTime()) {
            endInput.value = formatLocalIso(slotStart);
            updateBookingEstimate();
            return;
        }
        if (currentSpanMs > 3600000 && slotStart.getTime() === selStart.getTime()) {
            startInput.value = formatLocalIso(slotEnd);
            updateBookingEstimate();
            return;
        }
    }

    startInput.value = formatLocalIso(slotStart);
    endInput.value = formatLocalIso(slotEnd);
    updateBookingEstimate();
}

function renderRoomSlotGrid(form, startInput, endInput, bookedSlots) {
    const grid = document.getElementById("roomSlotGrid");
    const dateInput = document.getElementById("booking_date");
    const badgeEl = document.getElementById("slotSelectionBadge");
    if (!grid) return;

    const baseIso = startInput.value || (dateInput ? dateInput.value : "") || form.dataset.minTime || "";
    const datePart = baseIso.slice(0, 10);
    if (!datePart) return;

    if (dateInput && dateInput.value !== datePart) {
        dateInput.value = datePart;
    }

    const minDt = form.dataset.minTime ? new Date(form.dataset.minTime) : new Date();
    const selStart = startInput.value ? new Date(startInput.value) : null;
    const selEnd = endInput.value ? new Date(endInput.value) : null;

    grid.innerHTML = "";
    let selectedBoxes = 0;

    for (let hour = 9; hour <= 23; hour++) {
        const slotStart = new Date(`${datePart}T${pad2(hour)}:00`);
        const slotEnd = new Date(slotStart.getTime() + 3600000);
        const isPast = slotStart < minDt;
        const busy = hasSlotOverlap(slotStart, slotEnd, bookedSlots);
        const isSelected = Boolean(selStart && selEnd && selStart < slotEnd && selEnd > slotStart);

        if (isSelected && !isPast && !busy) {
            selectedBoxes += 1;
        }

        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = `${pad2(hour)}:00`;

        if (isPast || busy) {
            btn.disabled = true;
            btn.className = "btn btn-sm btn-secondary opacity-50 text-decoration-line-through";
            btn.title = busy ? `${busy.status_text}: ${busy.label}` : "Đã qua thời gian này";
        } else {
            btn.className = isSelected ? "btn btn-sm btn-mb" : "btn btn-sm btn-outline-primary";
            btn.addEventListener("click", function () {
                handleSlotClick(slotStart, slotEnd, startInput, endInput, datePart);
            });
        }
        grid.appendChild(btn);
    }

    if (badgeEl) {
        if (selStart && selEnd && selEnd > selStart) {
            const hrs = ((selEnd - selStart) / 3600000).toFixed(2).replace(/\.00$/, "");
            const sStr = `${pad2(selStart.getHours())}:${pad2(selStart.getMinutes())}`;
            const eStr = `${pad2(selEnd.getHours())}:${pad2(selEnd.getMinutes())}`;
            badgeEl.textContent = selectedBoxes > 0
                ? `Đang chọn: ${selectedBoxes} ô (${hrs} giờ: ${sStr} – ${eStr})`
                : `Đang chọn: ${hrs} giờ (${sStr} – ${eStr})`;
        } else {
            badgeEl.textContent = "Chưa chọn giờ";
        }
    }
}

function updateBookingEstimate() {
    const form = document.getElementById("bookingForm");
    if (!form) return;

    const startInput = document.getElementById("start_time");
    const endInput = document.getElementById("end_time");
    const hoursEl = document.getElementById("calcHours");
    const totalEl = document.getElementById("calcRoomTotal");
    const depositEl = document.getElementById("calcDeposit");
    const vipSaveEl = document.getElementById("calcVipSave");
    const conflictAlert = document.getElementById("slotConflictAlert");
    const conflictText = document.getElementById("slotConflictText");
    const submitBtn = document.getElementById("bookingSubmitBtn");

    const rate = parseFloat(form.dataset.hourlyRate || "0");
    const vipDiscount = parseFloat(form.dataset.vipDiscount || "0");
    const minDt = form.dataset.minTime ? new Date(form.dataset.minTime) : null;
    const bookedSlots = getBookedSlots(form);
    const startDt = startInput.value ? new Date(startInput.value) : null;
    const endDt = endInput.value ? new Date(endInput.value) : null;

    renderRoomSlotGrid(form, startInput, endInput, bookedSlots);

    const conflict = startDt && endDt && endDt > startDt ? hasSlotOverlap(startDt, endDt, bookedSlots) : null;
    const isPastStart = Boolean(startDt && minDt && startDt < minDt);

    if (conflictAlert && submitBtn) {
        if (conflict) {
            conflictAlert.classList.remove("d-none");
            if (conflictText) {
                conflictText.textContent = `Khung giờ bị trùng với lịch ${conflict.status_text.toLowerCase()} (${conflict.label}). Vui lòng chọn giờ khác!`;
            }
            submitBtn.disabled = true;
        } else if (isPastStart) {
            conflictAlert.classList.remove("d-none");
            if (conflictText) {
                conflictText.textContent = "Giờ bắt đầu không được nhỏ hơn thời điểm hiện tại!";
            }
            submitBtn.disabled = true;
        } else {
            conflictAlert.classList.add("d-none");
            submitBtn.disabled = false;
        }
    }

    if (!startDt || !endDt || endDt <= startDt) {
        hoursEl.textContent = "-- giờ";
        totalEl.textContent = "0 VNĐ";
        depositEl.textContent = "0 VNĐ";
        if (vipSaveEl) vipSaveEl.textContent = "0";
        return;
    }

    const hours = (endDt - startDt) / 3600000;
    const roomTotal = Math.round(hours * rate);
    const deposit = Math.round(roomTotal * 0.3);

    hoursEl.textContent = hours.toFixed(2).replace(/\.00$/, "") + " giờ";
    totalEl.textContent = formatVnd(roomTotal);
    depositEl.textContent = formatVnd(deposit);
    if (vipSaveEl) {
        vipSaveEl.textContent = Math.round(roomTotal * vipDiscount).toLocaleString("vi-VN");
    }
}

function openExtendModal(bookingId, roomNumber, currentEndIso) {
    const form = document.getElementById("extendBookingForm");
    const codeEl = document.getElementById("extendRoomCode");
    const currentEl = document.getElementById("extendCurrentEnd");
    const inputEl = document.getElementById("new_end_time");

    if (form) form.action = `/my-bookings/${bookingId}/extend`;
    if (codeEl) codeEl.textContent = roomNumber;
    if (currentEl) currentEl.textContent = currentEndIso.replace("T", " ");
    if (inputEl) {
        inputEl.min = currentEndIso;
        inputEl.value = currentEndIso;
    }
}

function openCancelModal(bookingId, roomNumber) {
    const form = document.getElementById("cancelBookingForm");
    const codeEl = document.getElementById("cancelRoomCode");

    if (form) form.action = `/my-bookings/${bookingId}/cancel`;
    if (codeEl) codeEl.textContent = roomNumber;
}

document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("bookingForm");
    if (form) {
        const startEl = document.getElementById("start_time");
        const endEl = document.getElementById("end_time");
        const dateEl = document.getElementById("booking_date");
        startEl.addEventListener("change", updateBookingEstimate);
        startEl.addEventListener("input", updateBookingEstimate);
        endEl.addEventListener("change", updateBookingEstimate);
        endEl.addEventListener("input", updateBookingEstimate);
        if (dateEl) {
            dateEl.addEventListener("change", function () {
                if (!dateEl.value) return;
                const minDt = form.dataset.minTime ? new Date(form.dataset.minTime) : new Date();
                const bookedSlots = getBookedSlots(form);
                let pickedStart = new Date(`${dateEl.value}T09:00`);
                for (let hour = 9; hour <= 23; hour++) {
                    const s = new Date(`${dateEl.value}T${pad2(hour)}:00`);
                    const e = new Date(s.getTime() + 3600000);
                    if (s >= minDt && !hasSlotOverlap(s, e, bookedSlots)) {
                        pickedStart = s;
                        break;
                    }
                }
                const pickedEnd = new Date(pickedStart.getTime() + 3600000);
                startEl.value = formatLocalIso(pickedStart);
                endEl.value = formatLocalIso(pickedEnd);
                updateBookingEstimate();
            });
        }
        updateBookingEstimate();
    }
});


function updateTabletCartUI(data) {
    document.querySelectorAll(".tablet-cart-counter").forEach((element) => {
        element.textContent = data.total_quantity;
    });

    document.querySelectorAll(".tablet-cart-amount").forEach((element) => {
        element.textContent = formatVnd(data.total_amount);
    });
}

function addToTabletCart(menuItemId, quantity) {
    fetch("/api/tablet/cart", {
        method: "post",
        body: JSON.stringify({
            id: menuItemId,
            quantity: Number(quantity)
        }),
        headers: {
            "Content-Type": "application/json"
        }
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) {
            alert(data.error);
            return;
        }

        updateTabletCartUI(data);
    })
    .catch(() => alert("Không kết nối được với hệ thống."));
}


function updateTabletCart(menuItemId, quantity) {
    fetch(`/api/tablet/cart/${menuItemId}`, {
        method: "put",
        body: JSON.stringify({
            quantity: Number(quantity)
        }),
        headers: {
            "Content-Type": "application/json"
        }
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) {
            alert(data.error);
            return;
        }

        updateTabletCartUI(data);
    })
    .catch(() => alert("Không kết nối được với hệ thống."));
}


function deleteTabletCart(menuItemId) {
    if (!confirm("Bạn chắc chắn muốn xóa món này?")) return;

    fetch(`/api/tablet/cart/${menuItemId}`, {
        method: "delete"
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) {
            alert(data.error);
            return;
        }

        updateTabletCartUI(data);

        const row = document.getElementById(`tablet-cart-item-${menuItemId}`);
        if (row) row.remove();

        if (data.total_quantity === 0) {
            location.reload();
        }
    })
    .catch(() => alert("Không kết nối được với hệ thống."));
}

function confirmTabletOrder() {
    if (!confirm("Bạn xác nhận gửi các món này vào hóa đơn phòng?")) return;

    fetch("/api/tablet/order/confirm", {
        method: "post"
    })
    .then(res => res.json())
    .then(data => {
        if (data.status === 200) {
            window.location.href = "/tablet/order";
        } else {
            alert(data.error || "Chưa thể xác nhận món.");
        }
    })
    .catch(() => alert("Không kết nối được với hệ thống."));
}