function rect(x, y, w, h, r, f) {
  c.fillStyle = f;
  c.beginPath();
  c.roundRect(x, y, w, h, r);
  c.fill();
}
function dot(x, y, r, f) {
  c.fillStyle = f;
  c.beginPath();
  c.arc(x, y, r, 0, 2 * PI);
  c.fill();
}
function line(x, y, X, Y, w, f) {
  c.strokeStyle = f;
  c.lineWidth = w;
  c.lineCap = "round";
  c.beginPath();
  c.moveTo(x, y);
  c.lineTo(X, Y);
  c.stroke();
}
function star(x, y, r, f) {
  c.beginPath();
  for (let k = 0; k < 10; k++) {
    let a = (k * PI) / 5 - PI / 2,
      z = k % 2 ? r * 0.51 : r;
    c.lineTo(x + cos(a) * z, y + sin(a) * z);
  }
  c.closePath();
  c.fillStyle = f;
  c.fill();
}
function glow(x, y, r) {
  let g = c.createRadialGradient(x, y, 0, x, y, r);
  g.addColorStop(0, "#fff29799");
  g.addColorStop(1, "#ffd55a00");
  dot(x, y, r, g);
}
