function formatVnd(value) {
    return Math.round(value).toLocaleString("vi-VN") + " VNĐ";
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

    const rate = parseFloat(form.dataset.hourlyRate || "0");
    const vipDiscount = parseFloat(form.dataset.vipDiscount || "0");
    const startDt = startInput.value ? new Date(startInput.value) : null;
    const endDt = endInput.value ? new Date(endInput.value) : null;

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
        document.getElementById("start_time").addEventListener("change", updateBookingEstimate);
        document.getElementById("end_time").addEventListener("change", updateBookingEstimate);
        updateBookingEstimate();
    }
});
