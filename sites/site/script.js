document.getElementById('whatsappBtn').addEventListener('click', function(){
  const phone = '1234567890'; // Replace with your WhatsApp number
  const text = encodeURIComponent('Hello, I would like to book a service.');
  const url = `https://wa.me/${phone}?text=${text}`;
  window.open(url, '_blank');
});