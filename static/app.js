function drawDonut(elementId, labels, values) {
    const element = document.getElementById(elementId);
    if (!element || typeof Chart === "undefined") return;
    new Chart(element, {
        type: "doughnut",
        data: {
            labels: labels,
            datasets: [{
                data: values,
                backgroundColor: ["#5278e5", "#35ad83", "#f0ad52", "#9272dc", "#70b7cf", "#e27d83"],
                borderWidth: 0,
                hoverOffset: 5
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "68%",
            plugins: {
                legend: {
                    position: "bottom",
                    labels: { usePointStyle: true, pointStyle: "circle", padding: 18, boxWidth: 7, font: { size: 11 } }
                }
            }
        }
    });
}

document.addEventListener("DOMContentLoaded", function () {
    const selectAll = document.getElementById("selectAll");
    if (selectAll) {
        selectAll.addEventListener("change", function () {
            document.querySelectorAll('input[name="lead_ids"]').forEach(function (checkbox) {
                checkbox.checked = selectAll.checked;
            });
        });
    }
});
