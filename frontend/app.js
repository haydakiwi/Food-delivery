// Crew Eats frontend: one page, five steps that unlock in order.
//
//   1 Sign in  ->  2 Choose a restaurant  ->  3 Pick your dishes
//   ->  4 Your order (review, then place)  ->  5 Order status
//
// The backend decides what each account may do. The role chosen at sign in only
// says what the person expects; if it doesn't match the account's real role
// (from GET /customers/me), sign-in is refused with a message.

const { api } = window.FoodApi;

// Roles and demo accounts

// The four role groups M3 requires.
const AREAS = {
  customer: { role: "customer", title: "Customer" },
  restaurant: { role: "restaurant_owner", title: "Restaurant manager" },
  delivery: { role: "delivery_manager", title: "Delivery & orders" },
  admin: { role: "admin", title: "Admin & reports" },
};

// Seed accounts from data/customers.json (all use Password123!).
const DEMO_ACCOUNTS = {
  customer: { email: "alice@example.com", password: "Password123!" },
  restaurant: { email: "owner@example.com", password: "Password123!" },
  delivery: { email: "dispatch@example.com", password: "Password123!" },
  admin: { email: "admin@example.com", password: "Password123!" },
};

// Order progress shown in step 5. Only "placed" exists in the backend today;
// the rest follow the team's proposed M3 lifecycle and light up once it lands.
const ORDER_STEPS = [
  ["placed", "Placed"],
  ["accepted", "Accepted"],
  ["preparing", "Preparing"],
  ["ready_for_pickup", "Ready"],
  ["out_for_delivery", "On the way"],
  ["delivered", "Delivered"],
];

function areaForRole(role) {
  return Object.keys(AREAS).find((key) => AREAS[key].role === role) || null;
}

// State and helpers

const state = {
  me: null,
  signInArea: "customer",
  authMode: "signin", // "signin" | "register"
  authMessage: null, // { text, kind } shown above the sign-in form
  restaurantSearch: "",
  restaurant: null, // the chosen restaurant
  menu: [], // its menu items
  dishSearch: "",
  menuById: new Map(),
  cart: null,
  cartRestaurant: null,
  reviewing: false,
  editingAddress: false,
  orders: [], // newest first
  accountOpen: false,
};

const $ = (selector, root = document) => root.querySelector(selector);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function money(value) {
  return `$${Number(value || 0).toFixed(2)}`;
}

function firstName(name) {
  return String(name || "").trim().split(/\s+/)[0] || "there";
}

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function statusLabel(status) {
  const known = ORDER_STEPS.find(([key]) => key === status);
  if (known) return known[1];
  const text = String(status || "").replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function addressLine(address) {
  if (!address) return "No address";
  return `${address.street}, ${address.city}, ${address.province} ${address.postal_code}`;
}

function defaultAddress() {
  const addresses = (state.me && state.me.addresses) || [];
  return addresses.find((a) => a.is_default) || addresses[0] || null;
}

function cartCount() {
  return state.cart ? state.cart.items.reduce((sum, line) => sum + line.quantity, 0) : 0;
}

function body(stepId) {
  return $(`#${stepId} .step-body`);
}

function lockStep(stepId, text) {
  const section = $(`#${stepId}`);
  section.classList.add("locked");
  section.classList.remove("done");
  body(stepId).innerHTML = `<p class="locked-note">${escapeHtml(text)}</p>`;
}

function openStep(stepId, { done = false } = {}) {
  const section = $(`#${stepId}`);
  section.classList.remove("locked");
  section.classList.toggle("done", done);
}

function scrollToStep(stepId) {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  $(`#${stepId}`).scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
}

let toastTimer = null;
function toast(text, kind = "info") {
  const element = $("#toast");
  element.className = `toast ${kind === "error" ? "error" : ""}`;
  element.textContent = text;
  element.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    element.hidden = true;
  }, 3800);
}

// Wraps api(): an expired or invalid session signs the person out.
async function request(path, options) {
  try {
    return await api(path, options);
  } catch (error) {
    if (error.status === 401 && localStorage.getItem("token")) {
      signOut({ text: "Your session ended. Sign in again to continue.", kind: "info" });
    }
    throw error;
  }
}

// Session

async function signIn(email, password, area) {
  const result = await api("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  localStorage.setItem("token", result.access_token);

  const me = await api("/customers/me");
  const actual = areaForRole(me.role);
  if (actual !== area) {
    localStorage.removeItem("token");
    const expected = actual ? `“${AREAS[actual].title}”` : "another option";
    throw new Error(`${me.email} isn't a ${AREAS[area].title.toLowerCase()} account. Choose ${expected} to sign in.`);
  }
  state.me = me;
}

function signOut(message = null) {
  localStorage.removeItem("token");
  staffState.restaurants = [];
  staffState.restaurantId = null;
  staffState.menu = [];
  Object.assign(state, {
    me: null,
    restaurant: null,
    menu: [],
    cart: null,
    cartRestaurant: null,
    reviewing: false,
    editingAddress: false,
    orders: [],
    accountOpen: false,
    authMode: "signin",
    authMessage: message,
  });
  renderAll();
  scrollToStep("step-signin");
}

// Loads everything a signed-in customer needs: cart, its restaurant, orders.
async function loadCustomerData() {
  const [cart, orders] = await Promise.all([request("/carts"), request("/orders")]);
  state.orders = orders || [];
  if (state.orders[0]) await loadCustomerDelivery(state.orders[0]);
  await setCart(cart);
  if (!state.restaurant && state.cartRestaurant) {
    await chooseRestaurant(state.cartRestaurant.id, { scroll: false });
  }
}

async function setCart(cart) {
  state.cart = cart && cart.items && cart.items.length ? cart : null;
  if (!state.cart) {
    state.cartRestaurant = null;
    state.reviewing = false;
    return;
  }
  if (!state.cartRestaurant || state.cartRestaurant.id !== state.cart.restaurant_id) {
    state.cartRestaurant = await api(`/restaurants/${encodeURIComponent(state.cart.restaurant_id)}`);
  }
  const missing = state.cart.items.some((line) => !state.menuById.has(line.menu_item_id));
  if (missing) {
    const menu = await api(`/restaurants/${encodeURIComponent(state.cart.restaurant_id)}/menu`);
    menu.items.forEach((item) => state.menuById.set(item.id, item));
  }
}

// Top bar and account panel

function renderSession() {
  const session = $("#session");
  if (!state.me) {
    session.hidden = true;
    session.innerHTML = "";
    return;
  }
  const isCustomer = state.me.role === "customer";
  session.hidden = false;
  session.innerHTML = `
    <div class="who">
      <strong>${escapeHtml(state.me.name)}</strong>
      <span>${escapeHtml(AREAS[areaForRole(state.me.role)]?.title || state.me.role)}</span>
    </div>
    ${isCustomer ? `<button type="button" class="btn btn-quiet" data-action="toggle-account"
      aria-expanded="${state.accountOpen}" aria-controls="account">Account</button>` : ""}
    <button type="button" class="btn btn-quiet" data-action="sign-out">Sign out</button>`;
}

function renderAccount() {
  const panel = $("#account");
  if (!state.me || !state.accountOpen) {
    panel.hidden = true;
    panel.innerHTML = "";
    return;
  }
  panel.hidden = false;
  panel.innerHTML = `
    <div class="panel-head">
      <h2 id="account-title">Your account</h2>
      <button type="button" class="link-button" data-action="toggle-account">Close</button>
    </div>
    <form id="profile-form" class="form-grid two">
      <label class="field">Full name <input id="acc-name" value="${escapeHtml(state.me.name)}" required></label>
      <label class="field">Phone <input id="acc-phone" type="tel" value="${escapeHtml(state.me.phone || "")}"></label>
      <p class="muted span-2">Signed in as ${escapeHtml(state.me.email)}. Change your delivery address in step 4.</p>
      <p id="profile-message" class="message span-2" role="status"></p>
      <div class="span-2"><button class="btn" type="submit">Save changes</button></div>
    </form>
    <div class="danger-zone">
      <h3>Deactivate account</h3>
      <p>You'll be signed out and won't be able to sign in again. Your past orders are kept.</p>
      <p id="deactivate-message" class="message error" role="alert"></p>
      <button type="button" class="btn btn-danger" data-action="deactivate">Deactivate my account</button>
    </div>`;
}

// Step 1: sign in / register

function renderSignIn() {
  if (state.me) {
    openStep("step-signin", { done: true });
    body("step-signin").innerHTML = `
      <p class="done-note">Signed in as <strong>${escapeHtml(state.me.name)}</strong>
        (${escapeHtml(state.me.email)}).</p>`;
    return;
  }
  openStep("step-signin");

  const message = state.authMessage
    ? `<p class="message ${state.authMessage.kind}" role="status">${escapeHtml(state.authMessage.text)}</p>`
    : "";

  if (state.authMode === "register") {
    body("step-signin").innerHTML = `
      ${message}
      <form id="register-form" class="form-grid two auth-form" novalidate>
        <label class="field span-2">Full name <input id="reg-name" autocomplete="name" required></label>
        <label class="field">Email <input id="reg-email" type="email" autocomplete="email" required></label>
        <label class="field">Password <input id="reg-password" type="password" autocomplete="new-password" required></label>
        <label class="field">Phone <input id="reg-phone" type="tel" autocomplete="tel" required></label>
        <label class="field">Street address <input id="reg-street" autocomplete="street-address" required></label>
        <label class="field">City <input id="reg-city" autocomplete="address-level2" required></label>
        <label class="field">Province <input id="reg-province" autocomplete="address-level1" required></label>
        <label class="field">Postal code <input id="reg-postal" autocomplete="postal-code" required></label>
        <p id="register-message" class="message error span-2" role="alert"></p>
        <div class="span-2 form-actions">
          <button class="btn" type="submit">Create account</button>
          <button type="button" class="link-button" data-action="auth-mode" data-mode="signin">I already have an account</button>
        </div>
      </form>`;
    return;
  }

  const area = state.signInArea;
  const demo = DEMO_ACCOUNTS[area];
  const roleOptions = Object.entries(AREAS)
    .map(
      ([key, info]) => `
      <label class="role-option">
        <input type="radio" name="area" value="${key}"${key === area ? " checked" : ""}>
        <span>${escapeHtml(info.title)}</span>
      </label>`,
    )
    .join("");

  body("step-signin").innerHTML = `
    ${message}
    <form id="signin-form" class="form-grid auth-form" novalidate>
      <fieldset class="role-picker">
        <legend>Sign in as</legend>
        ${roleOptions}
      </fieldset>
      <div class="form-grid two">
        <label class="field">Email <input id="signin-email" type="email" autocomplete="username" required></label>
        <label class="field">Password <input id="signin-password" type="password" autocomplete="current-password" required></label>
      </div>
      <p class="demo-hint">
        ${
          demo
            ? `Demo account: <strong>${escapeHtml(demo.email)}</strong> / ${escapeHtml(demo.password)}
               <button type="button" class="link-button" data-action="use-demo">Fill it in</button>`
            : "No demo account for this role yet."
        }
      </p>
      <p id="signin-message" class="message error" role="alert"></p>
      <div class="form-actions">
        <button class="btn" type="submit">Sign in</button>
        ${
          area === "customer"
            ? `<button type="button" class="link-button" data-action="auth-mode" data-mode="register">Create a customer account</button>`
            : ""
        }
      </div>
    </form>`;
}

// Step 2: choose a restaurant

function renderRestaurantStep() {
  if (!state.me) return lockStep("step-restaurant", "Sign in to see restaurants.");
  openStep("step-restaurant", { done: Boolean(state.restaurant) });
  body("step-restaurant").innerHTML = `
    <p class="step-intro">What are you hungry for, ${escapeHtml(firstName(state.me.name))}?</p>
    <input id="restaurant-search" class="search-box" type="search" placeholder="Search restaurants or cuisines"
      aria-label="Search restaurants" value="${escapeHtml(state.restaurantSearch)}">
    <ul id="restaurant-results" class="restaurant-list"></ul>`;
  loadRestaurantResults();
}

async function loadRestaurantResults() {
  const list = $("#restaurant-results");
  if (!list) return;
  const params = new URLSearchParams();
  if (state.restaurantSearch) params.set("search", state.restaurantSearch);
  try {
    const restaurants = await api(`/restaurants?${params}`);
    if (!restaurants.length) {
      list.innerHTML = `<li class="muted">No restaurants match “${escapeHtml(state.restaurantSearch)}”.</li>`;
      return;
    }
    list.innerHTML = restaurants
      .map((r) => {
        const chosen = state.restaurant && state.restaurant.id === r.id;
        return `
        <li>
          <button type="button" class="restaurant-row${chosen ? " is-chosen" : ""}${r.is_open ? "" : " is-closed"}"
            data-action="choose-restaurant" data-id="${escapeHtml(r.id)}" aria-pressed="${chosen}">
            <span class="name">${escapeHtml(r.name)}</span>
            <span class="facts">${escapeHtml(r.cuisine)}, ★ ${Number(r.rating).toFixed(1)}, ${r.delivery_time_minutes} min,
              ${money(r.delivery_fee)} delivery</span>
            <span class="pill ${r.is_open ? "open" : "closed"}">${r.is_open ? "Open" : "Closed"}</span>
          </button>
        </li>`;
      })
      .join("");
  } catch (error) {
    list.innerHTML = `<li class="message error">Restaurants couldn't load: ${escapeHtml(error.message)}</li>`;
  }
}

async function chooseRestaurant(id, { scroll = true } = {}) {
  try {
    const [restaurant, menu] = await Promise.all([
      api(`/restaurants/${encodeURIComponent(id)}`),
      api(`/restaurants/${encodeURIComponent(id)}/menu`),
    ]);
    state.restaurant = restaurant;
    state.menu = menu.items;
    state.dishSearch = "";
    menu.items.forEach((item) => state.menuById.set(item.id, item));
  } catch (error) {
    toast(`That restaurant couldn't load: ${error.message}`, "error");
    return;
  }
  renderAll();
  if (scroll) scrollToStep("step-menu");
}

// Step 3: pick dishes

function renderMenuStep() {
  if (!state.me) return lockStep("step-menu", "Sign in, then choose a restaurant.");
  if (!state.restaurant) return lockStep("step-menu", "Choose a restaurant to see its menu.");
  openStep("step-menu", { done: Boolean(state.cart) });

  const r = state.restaurant;
  body("step-menu").innerHTML = `
    <div class="restaurant-banner">
      <h3>${escapeHtml(r.name)}</h3>
      <p>${escapeHtml(r.cuisine)}, ★ ${Number(r.rating).toFixed(1)}, ${r.delivery_time_minutes} min,
        ${money(r.delivery_fee)} delivery. ${escapeHtml(r.address)}</p>
      ${r.is_open ? "" : `<p class="pill closed">Closed right now. You can look, but not order.</p>`}
    </div>
    <input id="dish-search" class="search-box" type="search" placeholder="Search dishes"
      aria-label="Search dishes" value="${escapeHtml(state.dishSearch)}">
    <div id="menu-results"></div>`;
  renderMenuResults();
}

function renderMenuResults() {
  const box = $("#menu-results");
  if (!box) return;
  const query = state.dishSearch.toLowerCase();
  const items = state.menu.filter((item) =>
    [item.name, item.description, item.category].some((text) => String(text).toLowerCase().includes(query)),
  );
  if (!items.length) {
    box.innerHTML = `<p class="muted">No dishes match “${escapeHtml(state.dishSearch)}”.</p>`;
    return;
  }

  const groups = new Map();
  items.forEach((item) => {
    if (!groups.has(item.category)) groups.set(item.category, []);
    groups.get(item.category).push(item);
  });

  box.innerHTML = [...groups.entries()]
    .map(
      ([category, group]) => `
      <h3 class="menu-category">${escapeHtml(category)}</h3>
      <ul class="menu-items">
        ${group
          .map((item) => {
            const inCart = state.cart?.items.find((line) => line.menu_item_id === item.id);
            const canAdd = item.is_available && state.restaurant.is_open;
            const label = !item.is_available ? "Unavailable" : !state.restaurant.is_open ? "Closed" : "Add";
            return `
            <li class="menu-item${item.is_available ? "" : " is-unavailable"}">
              <div>
                <strong>${escapeHtml(item.name)}</strong>
                <p class="muted">${escapeHtml(item.description)}</p>
              </div>
              <span class="price">${money(item.price)}</span>
              <span class="in-cart">${inCart ? `${inCart.quantity} in order` : ""}</span>
              <button type="button" class="btn" data-action="add" data-item="${escapeHtml(item.id)}"
                ${canAdd ? "" : "disabled"}>${label}</button>
            </li>`;
          })
          .join("")}
      </ul>`,
    )
    .join("");
}

async function addDish(itemId, button) {
  const item = state.menuById.get(itemId);
  button.disabled = true;
  try {
    const cart = await request("/carts/items", {
      method: "POST",
      body: JSON.stringify({ menu_item_id: itemId, quantity: 1 }),
    });
    const wasEmpty = !state.cart;
    await setCart(cart);
    state.reviewing = false;
    renderAll();
    toast(wasEmpty ? `Added ${item.name}. Your order is open in step 4.` : `Added ${item.name}.`);
  } catch (error) {
    toast(error.message, "error");
    button.disabled = false;
  }
}

// Step 4: your order (edit, then review, then place)

function addressBlock() {
  const address = defaultAddress();
  if (state.editingAddress || !address) {
    const a = address || { street: "", city: "", province: "", postal_code: "" };
    return `
      <form id="address-form" class="form-grid two address-form">
        <label class="field span-2">Street address <input id="addr-street" value="${escapeHtml(a.street)}" required></label>
        <label class="field">City <input id="addr-city" value="${escapeHtml(a.city)}" required></label>
        <label class="field">Province <input id="addr-province" value="${escapeHtml(a.province)}" required></label>
        <label class="field">Postal code <input id="addr-postal" value="${escapeHtml(a.postal_code)}" required></label>
        <p class="muted span-2">Saved to your account. Past orders keep the address they were sent to.</p>
        <p id="address-message" class="message error span-2" role="alert"></p>
        <div class="span-2 form-actions">
          <button class="btn" type="submit">Save address</button>
          ${address ? `<button type="button" class="link-button" data-action="cancel-address">Cancel</button>` : ""}
        </div>
      </form>`;
  }
  return `
    <div class="address-current">
      <p>${escapeHtml(addressLine(address))}</p>
      <button type="button" class="link-button" data-action="edit-address">Change address</button>
    </div>`;
}

function orderLines({ editable }) {
  return state.cart.items
    .map((line) => {
      const item = state.menuById.get(line.menu_item_id);
      const name = item ? item.name : line.menu_item_id;
      const price = item ? item.price : 0;
      const quantity = editable
        ? `<div class="stepper" role="group" aria-label="Quantity of ${escapeHtml(name)}">
             <button type="button" data-action="qty" data-item="${escapeHtml(line.menu_item_id)}"
               data-qty="${line.quantity - 1}" aria-label="One fewer ${escapeHtml(name)}">−</button>
             <output>${line.quantity}</output>
             <button type="button" data-action="qty" data-item="${escapeHtml(line.menu_item_id)}"
               data-qty="${line.quantity + 1}" aria-label="One more ${escapeHtml(name)}">+</button>
           </div>`
        : `<span class="muted">× ${line.quantity}</span>`;
      return `
        <li class="ticket-line">
          <div><div class="name">${escapeHtml(name)}</div><div class="each">${money(price)} each</div></div>
          ${quantity}
          <span class="amount">${money(price * line.quantity)}</span>
        </li>`;
    })
    .join("");
}

function totalsBlock(source) {
  return `
    <div class="ticket-totals">
      <div><span>Subtotal</span><span>${money(source.subtotal)}</span></div>
      <div><span>Delivery fee</span><span>${money(source.delivery_fee)}</span></div>
      <div class="grand"><span>Total</span><span>${money(source.total)}</span></div>
    </div>`;
}

function renderOrderStep() {
  if (!state.me) return lockStep("step-order", "Sign in and add dishes to start an order.");
  if (!state.cart) return lockStep("step-order", "Add a dish to start your order.");
  openStep("step-order");

  const restaurantName = state.cartRestaurant ? state.cartRestaurant.name : "Your order";
  const address = defaultAddress();

  if (state.reviewing) {
    body("step-order").innerHTML = `
      <article class="ticket perforated order-ticket">
        <div class="ticket-head">
          <h3>Check your order from ${escapeHtml(restaurantName)}</h3>
        </div>
        <ul class="ticket-lines">${orderLines({ editable: false })}</ul>
        ${totalsBlock(state.cart)}
        <div class="deliver-to"><h4>Deliver to</h4><p>${escapeHtml(addressLine(address))}</p></div>
        <p class="muted">Prices are checked again when you place the order.</p>
        <p id="order-message" class="message error" role="alert"></p>
        <div class="form-actions">
          <button type="button" class="btn" data-action="place-order">Place order (${money(state.cart.total)})</button>
          <button type="button" class="link-button" data-action="back-to-edit">Back to edit</button>
        </div>
      </article>`;
    return;
  }

  body("step-order").innerHTML = `
    <article class="ticket perforated order-ticket">
      <div class="ticket-head">
        <h3>${escapeHtml(restaurantName)}</h3>
        <button type="button" class="link-button" data-action="clear-cart">Empty order</button>
      </div>
      <ul class="ticket-lines">${orderLines({ editable: true })}</ul>
      ${totalsBlock(state.cart)}
      <div class="deliver-to"><h4>Deliver to</h4>${addressBlock()}</div>
      <p id="order-message" class="message error" role="alert"></p>
      <button type="button" class="btn btn-wide" data-action="review"
        ${address && !state.editingAddress ? "" : "disabled"}>Review order</button>
    </article>`;
}

async function setQuantity(itemId, quantity) {
  try {
    const path = `/carts/items/${encodeURIComponent(itemId)}`;
    const cart =
      quantity <= 0
        ? await request(path, { method: "DELETE" })
        : await request(path, { method: "PATCH", body: JSON.stringify({ quantity }) });
    await setCart(cart);
    renderAll();
  } catch (error) {
    const message = $("#order-message");
    if (message) message.textContent = `That change didn't save: ${error.message}`;
  }
}

async function clearCart() {
  try {
    await request("/carts/items", { method: "DELETE" });
    await setCart(null);
    renderAll();
  } catch (error) {
    const message = $("#order-message");
    if (message) message.textContent = `The order couldn't be emptied: ${error.message}`;
  }
}

async function saveAddress() {
  const message = $("#address-message");
  const fields = {
    street: $("#addr-street").value.trim(),
    city: $("#addr-city").value.trim(),
    province: $("#addr-province").value.trim(),
    postal_code: $("#addr-postal").value.trim(),
  };
  if (Object.values(fields).some((value) => !value)) {
    message.textContent = "Fill in every address field.";
    return;
  }

  const addresses = [...(state.me.addresses || [])];
  let index = addresses.findIndex((a) => a.is_default);
  if (index < 0) index = addresses.length ? 0 : addresses.length;
  addresses[index] = { label: addresses[index]?.label || "Home", ...fields, is_default: true };

  try {
    state.me = await request("/customers/me", { method: "PATCH", body: JSON.stringify({ addresses }) });
    state.editingAddress = false;
    renderAll();
    toast("Address saved. New orders go here.");
  } catch (error) {
    message.textContent = `Address wasn't saved: ${error.message}`;
  }
}

async function placeOrder(button) {
  const message = $("#order-message");
  button.disabled = true;
  button.textContent = "Placing order…";
  try {
    const order = await request("/checkout", {
      method: "POST",
      body: JSON.stringify(defaultAddress()),
    });
    state.orders = [order, ...state.orders.filter((o) => o.id !== order.id)];
    await setCart(null);
    $("#toast").hidden = true;
    renderAll();
    scrollToStep("step-track");
  } catch (error) {
    button.disabled = false;
    button.textContent = "Place order";
    message.textContent = `Your order wasn't placed: ${error.message}`;
    // The cart may have changed (e.g. a dish became unavailable); refresh it.
    try {
      await setCart(await request("/carts"));
      renderMenuResults();
    } catch {
      /* keep the message above */
    }
  }
}

// Step 5: order status, driver, past orders

function tracker(status) {
  if (status === "cancelled") {
    return `<p class="pill closed">Cancelled</p>`;
  }
  const current = ORDER_STEPS.findIndex(([key]) => key === status);
  return `
    <ol class="tracker" aria-label="Order progress">
      ${ORDER_STEPS.map(([key, label], i) => {
        const cls = i < current ? "past" : i === current ? "current" : "";
        return `<li class="${cls}"${i === current ? ' aria-current="step"' : ""}>${label}</li>`;
      }).join("")}
    </ol>`;
}

// Customers can cancel while the restaurant hasn't started cooking.
const CANCELLABLE = new Set(["placed", "accepted"]);

// Driver details for the customer. Uses GET /orders/{id}/delivery when the
// backend offers it; until then the status alone says where the order is.
const trackState = { deliveryByOrder: new Map(), deliveryEndpoint: true };

async function loadCustomerDelivery(order) {
  if (!trackState.deliveryEndpoint) return;
  if (!["ready_for_pickup", "out_for_delivery", "delivered"].includes(order.status)) return;
  try {
    const delivery = await api(`/orders/${encodeURIComponent(order.id)}/delivery`);
    trackState.deliveryByOrder.set(order.id, delivery);
  } catch (error) {
    // "Not Found" with no detail means the route doesn't exist yet.
    if (error.status === 404 && error.message === "Not Found") trackState.deliveryEndpoint = false;
    if (error.status === 405) trackState.deliveryEndpoint = false;
  }
}

function driverBlock(order) {
  const delivery = trackState.deliveryByOrder.get(order.id);
  const driver = delivery && delivery.driver;
  if (driver && driver.name) {
    return `<p><strong>${escapeHtml(driver.name)}</strong>${driver.phone ? `, ${escapeHtml(driver.phone)}` : ""}</p>`;
  }
  if (order.status === "cancelled") return `<p class="muted">No driver. This order was cancelled.</p>`;
  if (order.status === "delivered") return `<p>Delivered. Enjoy your meal.</p>`;
  if (order.status === "out_for_delivery") return `<p>Your driver is on the way.</p>`;
  if (order.status === "ready_for_pickup") return `<p class="muted">Your order is ready. A driver is being assigned.</p>`;
  return `<p class="muted">Not assigned yet. A driver is assigned when the restaurant has your order ready.</p>`;
}

async function refreshOrders() {
  try {
    state.orders = (await request("/orders")) || [];
    if (state.orders[0]) await loadCustomerDelivery(state.orders[0]);
    renderTrackStep();
  } catch (error) {
    toast(`Orders couldn't refresh: ${error.message}`, "error");
  }
}

async function cancelOrder(orderId, button) {
  if (!window.confirm("Cancel this order? The restaurant won't prepare it.")) return;
  button.disabled = true;
  try {
    await request(`/orders/${encodeURIComponent(orderId)}/cancel`, { method: "POST" });
    toast("Order cancelled.");
    await refreshOrders();
  } catch (error) {
    button.disabled = false;
    const message = $("#track-message");
    if (message) message.textContent = `The order wasn't cancelled: ${error.message}`;
  }
}

function renderTrackStep() {
  if (!state.me) return lockStep("step-track", "Your order status shows here after you place an order.");
  if (!state.orders.length) return lockStep("step-track", "Place an order to see its status here.");
  openStep("step-track");

  const [latest, ...past] = state.orders;
  body("step-track").innerHTML = `
    <article class="ticket perforated order-ticket latest-order">
      <div class="ticket-head">
        <h3>${escapeHtml(latest.restaurant_name)}</h3>
        <span class="pill status">${escapeHtml(statusLabel(latest.status))}</span>
      </div>
      <div class="track-bar">
        <p class="order-meta">Order ${escapeHtml(latest.id)}, placed ${escapeHtml(formatDate(latest.created_at))}</p>
        <button type="button" class="link-button" data-action="refresh-orders">Refresh status</button>
      </div>
      ${tracker(latest.status)}
      <div class="info-grid">
        <div><h4>Deliver to</h4><p>${escapeHtml(addressLine(latest.delivery_address))}</p></div>
        <div><h4>Driver</h4>${driverBlock(latest)}</div>
      </div>
      <ul class="ticket-lines">
        ${latest.items
          .map(
            (item) => `<li class="ticket-line">
              <span class="name">${escapeHtml(item.name)}</span>
              <span class="muted">${item.quantity} × ${money(item.unit_price)}</span>
              <span class="amount">${money(item.line_total)}</span></li>`,
          )
          .join("")}
      </ul>
      ${totalsBlock(latest)}
      <p id="track-message" class="message error" role="alert"></p>
      ${
        CANCELLABLE.has(latest.status)
          ? `<div><button type="button" class="btn btn-quiet" data-action="cancel-order"
               data-order="${escapeHtml(latest.id)}">Cancel order</button>
             <span class="muted small">You can cancel until the restaurant starts preparing it.</span></div>`
          : ""
      }
    </article>
    ${
      past.length
        ? `<details class="past-orders">
             <summary>Past orders (${past.length})</summary>
             <ul>
               ${past
                 .map(
                   (o) => `<li>
                     <span><strong>${escapeHtml(o.restaurant_name)}</strong>
                       <span class="muted">${escapeHtml(formatDate(o.created_at))}, to ${escapeHtml(addressLine(o.delivery_address))}</span></span>
                     <span class="pill status">${escapeHtml(statusLabel(o.status))}</span>
                     <span class="amount">${money(o.total)}</span>
                   </li>`,
                 )
                 .join("")}
             </ul>
           </details>`
        : ""
    }`;
}

// Staff accounts

// Delivery manager data, loaded fresh on every render.
const dispatchState = { orders: [], deliveries: [], drivers: [] };

// Per-area data for staff screens.
const staffState = {
  orders: [], // this restaurant's orders
  restaurants: [], // restaurants this manager runs
  restaurantId: null, // the one being managed
  menu: [],
};

function renderStaff() {
  const area = state.me ? areaForRole(state.me.role) : null;
  const isStaff = Boolean(area && area !== "customer");

  document.querySelectorAll(".customer-step").forEach((section) => {
    section.hidden = isStaff;
  });
  const staff = $("#staff");
  staff.hidden = !isStaff;
  if (!isStaff) return;

  $("#staff-title").textContent = AREAS[area].title;
  if (area === "admin") return renderReports();
  if (area === "restaurant") return renderManager();
  if (area === "delivery") return renderDispatch();
}

// ---------------------------------------------------------------------------
// Staff: delivery manager
// ---------------------------------------------------------------------------

const DELIVERY_LABELS = {
  pending_assignment: "Needs a driver",
  assigned: "Driver assigned",
  out_for_delivery: "Out for delivery",
  delivered: "Delivered",
};

function orderSummary(order) {
  if (!order) return `<span class="muted">Order details unavailable</span>`;
  const count = order.items.reduce((sum, item) => sum + item.quantity, 0);
  return `
    <span class="dish">${escapeHtml(order.restaurant_name)}</span>
    <span class="muted small">Order ${escapeHtml(order.id)}, ${count} ${count === 1 ? "item" : "items"},
      ${money(order.total)}. To ${escapeHtml(addressLine(order.delivery_address))}</span>`;
}

async function renderDispatch({ keepMessage = null } = {}) {
  body("staff").innerHTML = `<p class="muted">Loading orders and deliveries…</p>`;
  try {
    const [orders, deliveries, drivers] = await Promise.all([
      request("/orders/manage"),
      request("/deliveries"),
      request("/drivers"),
    ]);
    Object.assign(dispatchState, { orders, deliveries, drivers });
  } catch (error) {
    body("staff").innerHTML = `<p class="message error">Orders and deliveries couldn't load: ${escapeHtml(error.message)}</p>`;
    return;
  }

  const ordersById = new Map(dispatchState.orders.map((o) => [o.id, o]));
  const driversById = new Map(dispatchState.drivers.map((d) => [d.id, d]));
  const deliveredOrderIds = new Set(dispatchState.deliveries.map((d) => d.order_id));
  const activeDrivers = dispatchState.drivers.filter((d) => d.is_active);

  const ready = dispatchState.orders.filter((o) => o.status === "ready_for_pickup" && !deliveredOrderIds.has(o.id));
  const inKitchen = dispatchState.orders.filter((o) => ["placed", "accepted", "preparing"].includes(o.status));
  const active = dispatchState.deliveries.filter((d) => d.status !== "delivered");
  const done = dispatchState.deliveries.filter((d) => d.status === "delivered");

  const readyRows = ready.length
    ? `<ul class="work-list">${ready
        .map(
          (o) => `<li>
            <div>${orderSummary(o)}</div>
            <button type="button" class="btn" data-action="create-delivery" data-order="${escapeHtml(o.id)}">Create delivery</button>
          </li>`,
        )
        .join("")}</ul>`
    : `<p class="empty-note">No orders are waiting for pickup. Restaurants mark orders ready when the food is done.</p>`;

  const driverOptions = activeDrivers
    .map((d) => `<option value="${escapeHtml(d.id)}">${escapeHtml(d.name)}</option>`)
    .join("");

  const activeRows = active.length
    ? `<ul class="work-list">${active
        .map((d) => {
          const driver = driversById.get(d.driver_id);
          let action = "";
          if (d.status === "pending_assignment") {
            action = activeDrivers.length
              ? `<div class="inline-form">
                   <label class="sr-only" for="driver-${escapeHtml(d.id)}">Driver for ${escapeHtml(d.order_id)}</label>
                   <select id="driver-${escapeHtml(d.id)}">${driverOptions}</select>
                   <button type="button" class="btn" data-action="assign-driver" data-delivery="${escapeHtml(d.id)}">Assign</button>
                 </div>`
              : `<span class="muted small">No active drivers available.</span>`;
          } else if (d.status === "assigned") {
            action = `<button type="button" class="btn" data-action="dispatch-delivery" data-delivery="${escapeHtml(d.id)}">Send out for delivery</button>`;
          } else if (d.status === "out_for_delivery") {
            action = `<button type="button" class="btn" data-action="complete-delivery" data-delivery="${escapeHtml(d.id)}">Mark delivered</button>`;
          }
          return `<li>
            <div>
              ${orderSummary(ordersById.get(d.order_id))}
              <span class="small"><span class="pill status">${escapeHtml(DELIVERY_LABELS[d.status] || d.status)}</span>
                ${driver ? `Driver: <strong>${escapeHtml(driver.name)}</strong>` : ""}</span>
            </div>
            ${action}
          </li>`;
        })
        .join("")}</ul>`
    : `<p class="empty-note">No deliveries in progress.</p>`;

  const kitchenRows = inKitchen.length
    ? `<ul class="plain-list">${inKitchen
        .map((o) => `<li><span>${escapeHtml(o.restaurant_name)}, order ${escapeHtml(o.id)}</span>
          <span class="pill status">${escapeHtml(statusLabel(o.status))}</span></li>`)
        .join("")}</ul>`
    : `<p class="empty-note">Nothing in the kitchens right now.</p>`;

  const doneRows = done.length
    ? `<details class="past-orders"><summary>Delivered (${done.length})</summary><ul>${done
        .map((d) => {
          const order = ordersById.get(d.order_id);
          const driver = driversById.get(d.driver_id);
          return `<li><span><strong>${escapeHtml(order ? order.restaurant_name : d.order_id)}</strong>
            <span class="muted">Order ${escapeHtml(d.order_id)}${driver ? `, by ${escapeHtml(driver.name)}` : ""}${
              d.delivered_at ? `, ${escapeHtml(formatDate(d.delivered_at))}` : ""}</span></span>
            <span class="pill open">Delivered</span><span></span></li>`;
        })
        .join("")}</ul></details>`
    : "";

  body("staff").innerHTML = `
    <div class="staff-toolbar">
      <p class="step-intro">${ready.length} ready for pickup, ${active.length} in progress</p>
      <button type="button" class="btn btn-quiet" data-action="refresh-dispatch">Refresh</button>
    </div>
    ${keepMessage ? `<p class="message ok" role="status">${escapeHtml(keepMessage)}</p>` : ""}
    <p id="dispatch-message" class="message error" role="alert"></p>
    <div class="staff-grid">
      <section class="staff-card wide" aria-labelledby="ready-title">
        <h3 id="ready-title">Ready for pickup</h3>
        ${readyRows}
      </section>
      <section class="staff-card wide" aria-labelledby="active-title">
        <h3 id="active-title">Deliveries in progress</h3>
        ${activeRows}
        <p class="muted small">A driver must be assigned before an order can go out. Marking a delivery delivered also
          marks the order delivered.</p>
      </section>
      <section class="staff-card" aria-labelledby="kitchen-title">
        <h3 id="kitchen-title">Still in the kitchen</h3>
        ${kitchenRows}
      </section>
      <section class="staff-card" aria-labelledby="done-title">
        <h3 id="done-title">Finished</h3>
        ${doneRows || `<p class="empty-note">No deliveries finished yet.</p>`}
      </section>
    </div>`;
}

async function dispatchAction(path, body, okText, button) {
  if (button) button.disabled = true;
  try {
    await request(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
    await renderDispatch({ keepMessage: okText });
  } catch (error) {
    if (button) button.disabled = false;
    const message = $("#dispatch-message");
    if (message) message.textContent = `That didn't work: ${error.message}`;
  }
}

// ---------------------------------------------------------------------------
// Staff: admin reports
// ---------------------------------------------------------------------------

async function renderReports() {
  body("staff").innerHTML = `<p class="muted">Loading reports…</p>`;

  let revenue;
  let topItems;
  let statusCounts;
  try {
    [revenue, topItems, statusCounts] = await Promise.all([
      request("/reports/revenue-by-restaurant"),
      request("/reports/top-items?limit=10"),
      request("/reports/order-status-counts"),
    ]);
  } catch (error) {
    body("staff").innerHTML = `<p class="message error">Reports couldn't load: ${escapeHtml(error.message)}</p>`;
    return;
  }

  const totalRevenue = revenue.reduce((sum, row) => sum + row.revenue, 0);
  const totalDelivered = revenue.reduce((sum, row) => sum + row.delivered_order_count, 0);
  const totalOrders = statusCounts.reduce((sum, row) => sum + row.count, 0);
  const maxCount = Math.max(1, ...statusCounts.map((row) => row.count));

  const revenueTable = revenue.length
    ? `<table class="data-table">
         <thead><tr><th scope="col">Restaurant</th><th scope="col" class="num">Delivered orders</th><th scope="col" class="num">Revenue</th></tr></thead>
         <tbody>
           ${revenue
             .map(
               (row) => `<tr><td>${escapeHtml(row.restaurant_name)}</td>
                 <td class="num">${row.delivered_order_count}</td><td class="num">${money(row.revenue)}</td></tr>`,
             )
             .join("")}
         </tbody>
         <tfoot><tr><th scope="row">All restaurants</th><td class="num">${totalDelivered}</td><td class="num">${money(totalRevenue)}</td></tr></tfoot>
       </table>`
    : `<p class="empty-note">No delivered orders yet, so there's no revenue to show.</p>`;

  const topList = topItems.length
    ? `<ol class="rank-list">
         ${topItems
           .map((row) => `<li><span>${escapeHtml(row.name)}</span><strong>${row.quantity} ordered</strong></li>`)
           .join("")}
       </ol>`
    : `<p class="empty-note">No orders yet.</p>`;

  const statusBars = `
    <ul class="bar-list">
      ${statusCounts
        .map(
          (row) => `<li>
            <span class="bar-label">${escapeHtml(statusLabel(row.status))}</span>
            <span class="bar" aria-hidden="true"><span style="width:${(row.count / maxCount) * 100}%"></span></span>
            <strong>${row.count}</strong>
          </li>`,
        )
        .join("")}
    </ul>`;

  body("staff").innerHTML = `
    <div class="staff-toolbar">
      <p class="step-intro">${totalOrders} ${totalOrders === 1 ? "order" : "orders"} so far</p>
      <button type="button" class="btn btn-quiet" data-action="refresh-reports">Refresh</button>
    </div>
    <div class="staff-grid">
      <section class="staff-card wide" aria-labelledby="rev-title">
        <h3 id="rev-title">Revenue by restaurant</h3>
        ${revenueTable}
        <p class="muted small">Counts delivered orders only, using the food subtotal (delivery fees excluded).
          Cancelled orders never count.</p>
      </section>
      <section class="staff-card" aria-labelledby="top-title">
        <h3 id="top-title">Most-ordered dishes</h3>
        ${topList}
        <p class="muted small">Cancelled orders excluded. Dishes with the same count are listed by name.</p>
      </section>
      <section class="staff-card" aria-labelledby="status-title">
        <h3 id="status-title">Orders by status</h3>
        ${statusBars}
      </section>
    </div>`;
}

// Staff: restaurant manager

async function renderManager({ keepMessage = null } = {}) {
  body("staff").innerHTML = `<p class="muted">Loading your restaurant…</p>`;
  try {
    const all = await request("/restaurants");
    staffState.restaurants = all.filter((r) => r.owner_id === state.me.id);
    if (!staffState.restaurants.some((r) => r.id === staffState.restaurantId)) {
      staffState.restaurantId = staffState.restaurants[0]?.id || null;
    }
    if (staffState.restaurantId) {
      const id = encodeURIComponent(staffState.restaurantId);
      const [menu, orders] = await Promise.all([
        request(`/restaurants/${id}/menu`),
        request(`/restaurants/${id}/orders`),
      ]);
      staffState.menu = menu.items;
      staffState.orders = orders;
    }
  } catch (error) {
    body("staff").innerHTML = `<p class="message error">Your restaurant couldn't load: ${escapeHtml(error.message)}</p>`;
    return;
  }

  if (!staffState.restaurantId) {
    body("staff").innerHTML = `
      <p class="empty-note">No restaurant is linked to ${escapeHtml(state.me.email)} yet.
        An admin links a restaurant to its manager.</p>`;
    return;
  }

  const r = staffState.restaurants.find((x) => x.id === staffState.restaurantId);
  const picker =
    staffState.restaurants.length > 1
      ? `<label class="field">Restaurant
           <select id="manage-restaurant">
             ${staffState.restaurants
               .map((x) => `<option value="${escapeHtml(x.id)}"${x.id === r.id ? " selected" : ""}>${escapeHtml(x.name)}</option>`)
               .join("")}
           </select></label>`
      : "";

  const rows = staffState.menu
    .map(
      (item) => `
      <tr data-item="${escapeHtml(item.id)}">
        <th scope="row"><span class="dish">${escapeHtml(item.name)}</span><span class="muted small">${escapeHtml(item.category)}</span></th>
        <td><label class="sr-only" for="price-${escapeHtml(item.id)}">Price of ${escapeHtml(item.name)}</label>
          <span class="price-input">$<input id="price-${escapeHtml(item.id)}" type="number" min="0.01" step="0.01"
            value="${Number(item.price).toFixed(2)}"></span></td>
        <td><label class="toggle"><input type="checkbox" id="avail-${escapeHtml(item.id)}"${item.is_available ? " checked" : ""}>
          Available</label></td>
        <td><button type="button" class="btn btn-quiet" data-action="save-dish" data-item="${escapeHtml(item.id)}">Save</button></td>
      </tr>`,
    )
    .join("");

  body("staff").innerHTML = `
    ${picker}
    ${keepMessage ? `<p class="message ok" role="status">${escapeHtml(keepMessage)}</p>` : ""}
    <div class="staff-grid">
      <section class="staff-card wide" aria-labelledby="rest-title">
        <div class="staff-card-head">
          <h3 id="rest-title">${escapeHtml(r.name)}</h3>
          <span class="pill ${r.is_open ? "open" : "closed"}">${r.is_open ? "Open" : "Closed"}</span>
        </div>
        <form id="restaurant-form" class="form-grid three">
          <label class="field">Delivery fee ($)
            <input id="rest-fee" type="number" min="0" step="0.01" value="${Number(r.delivery_fee).toFixed(2)}" required></label>
          <label class="field">Delivery time (minutes)
            <input id="rest-time" type="number" min="1" step="1" value="${r.delivery_time_minutes}" required></label>
          <div class="form-actions align-end">
            <button class="btn" type="submit">Save details</button>
            <button type="button" class="btn ${r.is_open ? "btn-danger" : ""}" data-action="toggle-open">
              ${r.is_open ? "Close restaurant" : "Open restaurant"}</button>
          </div>
        </form>
        <p id="rest-message" class="message error" role="alert"></p>
      </section>

      <section class="staff-card wide" aria-labelledby="incoming-title">
        <div class="staff-card-head">
          <h3 id="incoming-title">Incoming orders</h3>
          <button type="button" class="link-button" data-action="refresh-manager">Refresh</button>
        </div>
        ${incomingOrders()}
        <p id="orders-message" class="message error" role="alert"></p>
      </section>

      <section class="staff-card wide" aria-labelledby="menu-manage-title">
        <h3 id="menu-manage-title">Menu</h3>
        <p class="muted small">Price and availability changes apply to new checkouts. Orders already placed keep
          the prices they were placed at.</p>
        ${
          staffState.menu.length
            ? `<div class="table-scroll"><table class="data-table menu-table">
                 <thead><tr><th scope="col">Dish</th><th scope="col">Price</th><th scope="col">Availability</th><th scope="col"><span class="sr-only">Save</span></th></tr></thead>
                 <tbody>${rows}</tbody></table></div>`
            : `<p class="empty-note">No dishes yet. Add your first one below.</p>`
        }
        <p id="menu-message" class="message error" role="alert"></p>
      </section>

      <section class="staff-card wide" aria-labelledby="add-dish-title">
        <h3 id="add-dish-title">Add a dish</h3>
        <form id="dish-form" class="form-grid two">
          <label class="field">Name <input id="dish-name" required></label>
          <label class="field">Category <input id="dish-category" placeholder="e.g. Sides" required></label>
          <label class="field">Price ($) <input id="dish-price" type="number" min="0.01" step="0.01" required></label>
          <label class="toggle align-end"><input id="dish-available" type="checkbox" checked> Available now</label>
          <label class="field span-2">Description <input id="dish-description"></label>
          <p id="dish-message" class="message error span-2" role="alert"></p>
          <div class="span-2"><button class="btn" type="submit">Add dish</button></div>
        </form>
      </section>
    </div>`;
}

// The restaurant moves each order one step at a time; delivery takes over after "ready".
const KITCHEN_NEXT = {
  placed: ["accepted", "Accept order"],
  accepted: ["preparing", "Start preparing"],
  preparing: ["ready_for_pickup", "Mark ready for pickup"],
};

function incomingOrders() {
  const open = (staffState.orders || []).filter((o) => ["placed", "accepted", "preparing", "ready_for_pickup"].includes(o.status));
  if (!open.length) return `<p class="empty-note">No open orders right now.</p>`;
  return `<ul class="work-list">${open
    .map((o) => {
      const next = KITCHEN_NEXT[o.status];
      const items = o.items.map((i) => `${i.quantity} × ${escapeHtml(i.name)}`).join(", ");
      return `<li>
        <div>
          <span class="dish">Order ${escapeHtml(o.id)} <span class="pill status">${escapeHtml(statusLabel(o.status))}</span></span>
          <span class="muted small">${items}. Placed ${escapeHtml(formatDate(o.created_at))}</span>
        </div>
        ${
          next
            ? `<button type="button" class="btn" data-action="advance-order" data-order="${escapeHtml(o.id)}"
                 data-status="${next[0]}">${next[1]}</button>`
            : `<span class="muted small">Waiting for a driver</span>`
        }
      </li>`;
    })
    .join("")}</ul>`;
}

async function advanceOrder(orderId, newStatus, button) {
  button.disabled = true;
  try {
    await request(`/orders/${encodeURIComponent(orderId)}/status`, {
      method: "PATCH",
      body: JSON.stringify({ new_status: newStatus }),
    });
    await renderManager({ keepMessage: `Order ${orderId} is now ${statusLabel(newStatus).toLowerCase()}.` });
  } catch (error) {
    button.disabled = false;
    const message = $("#orders-message");
    if (message) message.textContent = `Order ${orderId} wasn't updated: ${error.message}`;
  }
}

function managedRestaurant() {
  return staffState.restaurants.find((r) => r.id === staffState.restaurantId);
}

async function patchRestaurant(changes, okText) {
  const message = $("#rest-message");
  try {
    await request(`/restaurants/${encodeURIComponent(staffState.restaurantId)}`, {
      method: "PATCH",
      body: JSON.stringify(changes),
    });
    await renderManager({ keepMessage: okText });
  } catch (error) {
    if (message) message.textContent = `That change wasn't saved: ${error.message}`;
  }
}

async function saveDish(itemId) {
  const message = $("#menu-message");
  const item = staffState.menu.find((i) => i.id === itemId);
  const price = Number($(`#price-${CSS.escape(itemId)}`).value);
  const available = $(`#avail-${CSS.escape(itemId)}`).checked;
  if (!(price > 0)) {
    message.textContent = `Enter a price above $0 for ${item.name}.`;
    return;
  }
  const changes = {};
  if (Math.abs(price - item.price) > 0.0001) changes.price = Math.round(price * 100) / 100;
  if (available !== item.is_available) changes.is_available = available;
  if (!Object.keys(changes).length) {
    toast(`${item.name} has no changes to save.`);
    return;
  }
  try {
    await request(
      `/restaurants/${encodeURIComponent(staffState.restaurantId)}/menu/items/${encodeURIComponent(itemId)}`,
      { method: "PATCH", body: JSON.stringify(changes) },
    );
    await renderManager({ keepMessage: `Saved ${item.name}.` });
  } catch (error) {
    message.textContent = `${item.name} wasn't saved: ${error.message}`;
  }
}

async function createMenuItem() {
  const message = $("#dish-message");
  const name = $("#dish-name").value.trim();
  const category = $("#dish-category").value.trim();
  const price = Number($("#dish-price").value);
  if (!name || !category || !(price > 0)) {
    message.textContent = "Enter a name, a category and a price above $0.";
    return;
  }
  try {
    await request(`/restaurants/${encodeURIComponent(staffState.restaurantId)}/menu/items`, {
      method: "POST",
      body: JSON.stringify({
        name,
        category,
        price: Math.round(price * 100) / 100,
        description: $("#dish-description").value.trim(),
        is_available: $("#dish-available").checked,
      }),
    });
    await renderManager({ keepMessage: `Added ${name} to the menu.` });
  } catch (error) {
    message.textContent = `${name} wasn't added: ${error.message}`;
  }
}

// Render everything

function renderAll() {
  renderSession();
  renderAccount();
  renderSignIn();
  renderStaff();
  if (state.me && state.me.role !== "customer") return;
  renderRestaurantStep();
  renderMenuStep();
  renderOrderStep();
  renderTrackStep();
}

// Events (delegated, so re-rendered content needs no re-wiring)

document.addEventListener("click", async (event) => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  const { action } = target.dataset;

  if (action === "sign-out") signOut({ text: "You're signed out.", kind: "ok" });
  if (action === "auth-mode") {
    state.authMode = target.dataset.mode;
    state.authMessage = null;
    renderSignIn();
  }
  if (action === "use-demo") {
    const demo = DEMO_ACCOUNTS[state.signInArea];
    $("#signin-email").value = demo.email;
    $("#signin-password").value = demo.password;
  }
  if (action === "toggle-account") {
    state.accountOpen = !state.accountOpen;
    renderSession();
    renderAccount();
    if (state.accountOpen) $("#account").scrollIntoView({ block: "start" });
  }
  if (action === "deactivate") deactivateAccount();
  if (action === "choose-restaurant") chooseRestaurant(target.dataset.id);
  if (action === "add") addDish(target.dataset.item, target);
  if (action === "qty") setQuantity(target.dataset.item, Number(target.dataset.qty));
  if (action === "clear-cart") clearCart();
  if (action === "edit-address") {
    state.editingAddress = true;
    renderOrderStep();
    $("#addr-street")?.focus();
  }
  if (action === "cancel-address") {
    state.editingAddress = false;
    renderOrderStep();
  }
  if (action === "review") {
    state.reviewing = true;
    renderOrderStep();
    scrollToStep("step-order");
  }
  if (action === "back-to-edit") {
    state.reviewing = false;
    renderOrderStep();
  }
  if (action === "place-order") placeOrder(target);
  if (action === "refresh-reports") renderReports();
  if (action === "refresh-orders") refreshOrders();
  if (action === "cancel-order") cancelOrder(target.dataset.order, target);
  if (action === "refresh-manager") renderManager();
  if (action === "advance-order") advanceOrder(target.dataset.order, target.dataset.status, target);
  if (action === "refresh-dispatch") renderDispatch();
  if (action === "create-delivery") {
    dispatchAction("/deliveries", { order_id: target.dataset.order }, `Delivery created for order ${target.dataset.order}. Assign a driver next.`, target);
  }
  if (action === "assign-driver") {
    const select = $(`#driver-${CSS.escape(target.dataset.delivery)}`);
    const driver = dispatchState.drivers.find((d) => d.id === select.value);
    dispatchAction(`/deliveries/${encodeURIComponent(target.dataset.delivery)}/assign`, { driver_id: select.value },
      `${driver ? driver.name : "Driver"} assigned.`, target);
  }
  if (action === "dispatch-delivery") {
    dispatchAction(`/deliveries/${encodeURIComponent(target.dataset.delivery)}/dispatch`, null, "Out for delivery.", target);
  }
  if (action === "complete-delivery") {
    dispatchAction(`/deliveries/${encodeURIComponent(target.dataset.delivery)}/complete`, null, "Delivered. The order is complete.", target);
  }
  if (action === "save-dish") saveDish(target.dataset.item);
  if (action === "toggle-open") {
    const r = managedRestaurant();
    patchRestaurant({ is_open: !r.is_open }, r.is_open ? `${r.name} is now closed.` : `${r.name} is now open.`);
  }
});

document.addEventListener("change", (event) => {
  if (event.target.id === "manage-restaurant") {
    staffState.restaurantId = event.target.value;
    renderManager();
  }
  if (event.target.name === "area") {
    state.signInArea = event.target.value;
    state.authMessage = null;
    renderSignIn();
    $(`input[name=area][value=${state.signInArea}]`)?.focus();
  }
});

let searchTimer = null;
document.addEventListener("input", (event) => {
  if (event.target.id === "restaurant-search") {
    state.restaurantSearch = event.target.value.trim();
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadRestaurantResults, 250);
  }
  if (event.target.id === "dish-search") {
    state.dishSearch = event.target.value.trim();
    renderMenuResults();
  }
});

document.addEventListener("submit", async (event) => {
  const form = event.target;
  event.preventDefault();

  if (form.id === "signin-form") {
    const message = $("#signin-message");
    const email = $("#signin-email").value.trim();
    const password = $("#signin-password").value;
    if (!email || !password) {
      message.textContent = "Enter your email and password.";
      return;
    }
    try {
      await signIn(email, password, state.signInArea);
      state.authMessage = null;
      if (state.me.role === "customer") await loadCustomerData();
      renderAll();
      scrollToStep(state.me.role === "customer" ? "step-restaurant" : "staff");
    } catch (error) {
      message.textContent = error.message;
    }
  }

  if (form.id === "register-form") {
    const message = $("#register-message");
    const value = (id) => $(`#${id}`).value.trim();
    const ids = ["reg-name", "reg-email", "reg-password", "reg-phone", "reg-street", "reg-city", "reg-province", "reg-postal"];
    if (ids.some((id) => !value(id))) {
      message.textContent = "Fill in every field.";
      return;
    }
    try {
      await api("/customers/register", {
        method: "POST",
        body: JSON.stringify({
          name: value("reg-name"),
          email: value("reg-email"),
          password: $("#reg-password").value,
          phone: value("reg-phone"),
          addresses: [
            {
              label: "Home",
              street: value("reg-street"),
              city: value("reg-city"),
              province: value("reg-province"),
              postal_code: value("reg-postal"),
              is_default: true,
            },
          ],
        }),
      });
      await signIn(value("reg-email"), $("#reg-password").value, "customer");
      await loadCustomerData();
      renderAll();
      toast("Welcome to Crew Eats. Your account is ready.");
      scrollToStep("step-restaurant");
    } catch (error) {
      message.textContent = error.message;
    }
  }

  if (form.id === "address-form") saveAddress();
  if (form.id === "dish-form") createMenuItem();
  if (form.id === "restaurant-form") {
    const fee = Number($("#rest-fee").value);
    const minutes = Number($("#rest-time").value);
    if (!(fee >= 0) || !(minutes >= 1) || !Number.isInteger(minutes)) {
      $("#rest-message").textContent = "Enter a delivery fee of $0 or more and a whole number of minutes.";
    } else {
      patchRestaurant(
        { delivery_fee: Math.round(fee * 100) / 100, delivery_time_minutes: minutes },
        "Restaurant details saved.",
      );
    }
  }
  if (form.id === "profile-form") saveProfile();
});

async function saveProfile() {
  const message = $("#profile-message");
  const name = $("#acc-name").value.trim();
  if (!name) {
    message.className = "message error span-2";
    message.textContent = "Enter your name.";
    return;
  }
  const payload = { name };
  const phone = $("#acc-phone").value.trim();
  if (phone) payload.phone = phone;
  try {
    state.me = await request("/customers/me", { method: "PATCH", body: JSON.stringify(payload) });
    renderSession();
    renderSignIn();
    message.className = "message ok span-2";
    message.textContent = "Changes saved.";
  } catch (error) {
    message.className = "message error span-2";
    message.textContent = `Changes weren't saved: ${error.message}`;
  }
}

async function deactivateAccount() {
  const ok = window.confirm(
    "Deactivate your account? You'll be signed out and won't be able to sign in again. Your past orders are kept.",
  );
  if (!ok) return;
  try {
    await request("/customers/me/deactivate", { method: "POST" });
    signOut({ text: "Your account is deactivated.", kind: "info" });
  } catch (error) {
    $("#deactivate-message").textContent = `Your account wasn't deactivated: ${error.message}`;
  }
}

// ---------------------------------------------------------------------------
// Start
// ---------------------------------------------------------------------------

(async function start() {
  if (localStorage.getItem("token")) {
    try {
      state.me = await api("/customers/me");
      if (state.me.role === "customer") await loadCustomerData();
    } catch {
      localStorage.removeItem("token");
      state.me = null;
    }
  }
  renderAll();
})();