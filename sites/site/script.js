// Mobile navigation toggle
const menuToggle = document.getElementById('menuToggle');
const nav = document.getElementById('nav');

menuToggle.addEventListener('click', () => {
  nav.classList.toggle('show');
});

// Simple form handling (demo only)
const contactForm = document.getElementById('contactForm');
contactForm.addEventListener('submit', (e) => {
  e.preventDefault();
  const name = contactForm.querySelector('input[type="text"]').value.trim();
  const email = contactForm.querySelector('input[type="email"]').value.trim();
  const message = contactForm.querySelector('textarea').value.trim();
  if (name && email && message) {
    alert(`Thank you, ${name}! Your message has been received.`);
    contactForm.reset();
  } else {
    alert('Please fill in all fields.');
  }
});