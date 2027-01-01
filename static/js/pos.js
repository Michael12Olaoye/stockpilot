const pos = document.getElementById("pos");
const csrfToken = pos.dataset.csrf;
const checkoutUrl = pos.dataset.checkoutUrl;

const cartList = document.getElementById("cart-items");
const totalEl = document.getElementById("cart-total");
const checkoutBtn = document.getElementById("checkout-btn");
const errorEl = document.getElementById("cart-error");
const searchInput = document.getElementById("product-search");

const cart = new Map(); // product id -> { id, name, price, stock, qty }
function newKey() {
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  return Date.now().toString(36) + Math.random().toString(36).slice(2);
}
let checkoutKey = newKey();

const naira = (n) =>
  "₦" + n.toLocaleString("en-NG", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function showError(message) {
  errorEl.textContent = message;
}

function makeButton(label, handler) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.textContent = label;
  btn.addEventListener("click", handler);
  return btn;
}

function addToCart(card) {
  const id = card.dataset.id;
  const stock = Number(card.dataset.stock);
  const existing = cart.get(id);

  if (existing) {
    if (existing.qty >= stock) {
      showError(`Only ${stock} in stock.`);
      return;
    }
    existing.qty += 1;
  } else {
    cart.set(id, {
      id,
      name: card.dataset.name,
      price: Number(card.dataset.price),
      stock,
      qty: 1,
    });
  }
  showError("");
  render();
}

function changeQty(id, delta) {
  const item = cart.get(id);
  const next = item.qty + delta;
  if (next < 1) {
    cart.delete(id);
  } else if (next > item.stock) {
    showError(`Only ${item.stock} in stock.`);
    return;
  } else {
    item.qty = next;
    showError("");
  }
  render();
}

function render() {
  checkoutKey = newKey();
  cartList.innerHTML = "";
  let total = 0;

  if (cart.size === 0) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "Cart is empty.";
    cartList.appendChild(empty);
  }

  cart.forEach((item) => {
    total += item.price * item.qty;

    const row = document.createElement("div");
    row.className = "cart-row";

    const info = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = item.name;
    const price = document.createElement("div");
    price.className = "muted";
    price.textContent = naira(item.price) + " each";
    info.append(name, price);

    const controls = document.createElement("div");
    controls.className = "qty";
    const qty = document.createElement("span");
    qty.textContent = item.qty;
    controls.append(
      makeButton("−", () => changeQty(item.id, -1)),
      qty,
      makeButton("+", () => changeQty(item.id, 1)),
      makeButton("×", () => { cart.delete(item.id); render(); })
    );

    row.append(info, controls);
    cartList.appendChild(row);
  });

  totalEl.textContent = naira(total);
  checkoutBtn.disabled = cart.size === 0;
}

document.getElementById("product-grid").addEventListener("click", (e) => {
  const card = e.target.closest(".product-card");
  if (card) addToCart(card);
});

searchInput.addEventListener("input", () => {
  const q = searchInput.value.trim().toLowerCase();
  document.querySelectorAll(".product-card").forEach((card) => {
    card.hidden = !card.dataset.name.toLowerCase().includes(q);
  });
});

checkoutBtn.addEventListener("click", async () => {
  if (cart.size === 0) return;
  checkoutBtn.disabled = true;
  try {
    const response = await fetch(checkoutUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
      },
      body: JSON.stringify({
        payment_method: document.getElementById("payment").value,
        items: [...cart.values()].map((i) => ({ id: i.id, quantity: i.qty })),
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      showError(data.error || "Checkout failed.");
      return;
    }
    window.location.href = data.receipt_url;
  } catch (err) {
    showError("Network error. Please try again.");
  } finally {
    checkoutBtn.disabled = cart.size === 0;
  }
});

render();