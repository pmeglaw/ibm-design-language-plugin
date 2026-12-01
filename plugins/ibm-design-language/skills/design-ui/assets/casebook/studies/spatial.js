const seats = document.querySelectorAll('.desks button');
const seatHeading = document.querySelector('.inspector h2');
const seatPosition = document.getElementById('seat-position');

for (const seat of seats) {
  seat.addEventListener('click', () => {
    for (const marker of seats) {
      marker.setAttribute('aria-pressed', String(marker === seat));
    }
    seatHeading.textContent = 'Seat ' + seat.textContent;
    seatPosition.textContent = seat.dataset.position;
  });
}
