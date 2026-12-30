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