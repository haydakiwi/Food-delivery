# Provenance


## Entry — Role A
- **Student(s):** Janhvi
- **Artifact:** `app/core/config.py`, `app/schemas/menu_item.py`, `app/repositories/restaurant_repository.py`, `app/repositories/menu_item_repository.py`, `data/menu_items.json`, `tests/test_restaurant_repository.py`, and `tests/test_menu_item_repository.py`
- **Label:** AI-ASSISTED
- **AI tool:** ChatGPT
- **Purpose:** Used AI to assist with understanding the Milestone 1 Role A requirements, planning the data-layer and persistence implementation, reviewing repository logic, troubleshooting issues, and assisting with testing and Git/GitHub workflow.
- **Influence:** AI guidance assisted with the MenuItem request/data models, Restaurant and MenuItem repository operations, stable ID generation, JSON persistence, validation of stored data, atomic file saving, and repository test coverage. I reviewed and understood the implementation, tested the repository behavior, and made the final implementation decisions.
- **Validation:** Ran the automated pytest suite and verified repository behavior for reading, creating, and updating restaurants and menu items. Verified stable ID generation, persistence across repository restarts, invalid/missing JSON handling, duplicate-ID detection, protection of IDs during updates, restaurant-linked menu items, and atomic file saving. The completed Milestone 1 project passed all 77 automated tests on the final merged `main`.
- **PR or commit:** Role A implementation PR #11 and associated Role A commits.


## Entry — Role B

- **Student(s):** Shukan
- **Artifact:** `app/schemas/menu.py`, `app/services/restaurant_service.py`, `app/api/routes/restaurants.py`, `tests/conftest.py`, `tests/test_restaurant_service.py`, and `tests/test_restaurants.py`
- **Label:** AI-ASSISTED
- **AI tool:** ChatGPT
- **Purpose:** Used AI to assist with understanding the Milestone 1 Role B requirements, planning the customer-facing restaurant and menu endpoints, reviewing service and route logic, troubleshooting implementation issues, and assisting with testing and Git/GitHub workflow.
- **Influence:** AI guidance assisted with restaurant search and filtering, restaurant detail retrieval, menu and menu-item retrieval, service-layer error handling, HTTP 404 responses, OpenAPI documentation, isolated test fixtures, and automated service and endpoint test coverage. I reviewed and understood the implementation, tested the customer-facing API behavior, and made the final implementation decisions.
- **Validation:** Ran the automated pytest suite and verified restaurant listing, case-insensitive name search, cuisine and open-status filtering, restaurant detail retrieval, restaurant menus, individual menu-item retrieval, unknown restaurant and menu-item handling, prevention of cross-restaurant menu-item access, and OpenAPI documentation. The completed Milestone 1 project passed all 77 automated tests on the final merged `main`.
- **PR or commit:** Role B implementation PR #12 and associated Role B commits.

## Entry — Role C

- **Student(s):** Jay Patel
- **Artifact:** `app/schemas/restaurant.py`, `app/services/restaurant_service.py`, `app/api/routes/restaurants.py`, `tests/test_restaurant_service.py`, and `tests/test_restaurants.py`
- **Label:** AI-ASSISTED
- **AI tool:** ChatGPT
- **Purpose:** Used ChatGPT to help interpret the Milestone 1 Role C requirements, plan the management endpoint implementation, review existing repository and customer-endpoint code, troubleshoot integration and test issues, review code changes, and assist with Git/GitHub workflow.
- **Influence:** AI guidance assisted with the Restaurant create/update request models, restaurant and menu-item management service methods, POST/PATCH routes, validation and error handling, business rules such as duplicate restaurant-name rejection and restaurant/menu-item ownership checks, and service/endpoint test coverage. I reviewed and understood the implementation, ran the code and tests, resolved issues found during integration, and made the final implementation decisions.
- **Validation:** Ran the complete pytest suite and verified all 77 tests passed. Verified successful and failure cases for restaurant and menu-item creation/update, HTTP 400/404/422 responses, JSON persistence, and OpenAPI documentation. 
- **PR or commit:** Role C implementation commit `c8dc948` and merged PR #15; integration test restoration commit `a8f67de`.


## Entry — Role D

- **Student(s):** Hayden
- **Artifact:** `frontend/index.html`, `frontend/app.js`, `frontend/styles.css`, `.github/workflows/ci.yml`, `app/main.py`, `README.md`, `docs/DECISION_RECEIPT.md`, and project submission/documentation files
- **Label:** AI-ASSISTED
- **AI tool:** ChatGPT
- **Purpose:** Used AI to assist with understanding the Milestone 1 Role D requirements, planning and implementing the frontend, integrating the frontend with the FastAPI backend, configuring continuous integration, preparing project documentation, troubleshooting integration issues, and assisting with Git/GitHub workflow.
- **Influence:** AI guidance assisted with the restaurant frontend interface, API requests between the frontend and backend, restaurant and menu display, restaurant create/update functionality, frontend styling, serving the frontend through FastAPI, GitHub Actions CI configuration, README documentation, and the Milestone 1 Decision Receipt. I reviewed and understood the implementation, tested the integrated application, and made the final implementation decisions.
- **Validation:** Ran the automated pytest suite and verified all 77 tests passed. Verified the `/health`, restaurant filtering, menu retrieval, `/frontend/`, and `/docs` endpoints, checked the frontend JavaScript, and tested frontend-to-backend integration. An integration issue where the frontend used `PUT` while the backend update endpoint required `PATCH` was corrected and revalidated. The final merged `main` passed the complete automated test suite and GitHub CI checks.
- **PR or commit:** Role D Milestone 1 implementation commits and subsequent frontend `PATCH` integration-fix PR.


Milestone #2

## Entry — M2 Member 1 (Data Models, Repositories and Persistence)

- **Student(s):** Janhvi
- **Artifact:** `app/repositories/json_repository.py`, `app/repositories/restaurant_repository.py`, `app/repositories/menu_item_repository.py`, `app/schemas/customer.py`, `app/schemas/cart.py`, `app/schemas/order.py`, `app/repositories/customer_repository.py`, `app/repositories/cart_repository.py`, `app/repositories/order_repository.py`, `app/repositories/integrity.py`, `app/core/config.py`, `data/customers.json`, `data/carts.json`, `data/orders.json`, `tests/test_customer_repository.py`, `tests/test_cart_repository.py`, `tests/test_order_repository.py`, and `tests/test_persistence_integration.py`
- **Label:** AI-ASSISTED
- **AI tool:** Claude
- **Purpose:** Used AI to plan the Milestone 2 data-layer work, split it into GitHub Issues, guide the shared repository refactor, help learn about the Customer, Cart and Order models, repositories, seed data and tests, and diagnose test and CI failures.
- **Influence:** For the JsonRepository refactor (Issue 1), I worked through it with AI guidance: AI explained what to move into the base class, and I updated the restaurant and menu item repositories; AI identified fixes for missing `return` statements and a missing `typing` import that only failed CI on Python 3.11/3.12. For Issues 2–4, AI taught how to write the Customer, Cart and Order models and repositories, the cross-file integrity check, the seed data and the repository and integration tests. I wrote the code in the project, ran the tests, reviewed the design decisions (cart stores item references not prices, orders store a price snapshot, orders are append-only, one active cart per customer, deactivated customers are kept rather than deleted), and coordinated the repository interfaces with Shukan and Jay.
- **Validation:** Ran the full pytest suite locally and through GitHub Actions CI. The original 77 M1 tests pass unchanged after the refactor, and the full suite passes with 147 tests on the final branch. Verified stable IDs, persistence across repository restarts, rejection of duplicate emails, invalid quantities, second active carts and inconsistent order totals without modifying the data file, validity of committed seed data, and cross-file relationship integrity in an integrated Customer → Menu → Cart → Order test with a simulated restart.
- **PR or commit:** PR #24 (JsonRepository refactor), PR #25 (Customer), PR #26 (Cart), PR #27 (Order).

## Entry — M2 Member 2 (Customer Accounts and Authentication)

### Student

- **Name:** Shukan
- **GitHub:** Shukan1712

### Contributions

- Implemented customer registration and sign-in API workflows.
- Implemented PBKDF2-SHA256 password hashing and password verification.
- Ensured repositories receive `password_hash` values and never plain-text passwords.
- Implemented signed, expiring bearer authentication tokens.
- Added shared `CurrentCustomer` and `require_roles` FastAPI dependencies.
- Implemented authenticated customer profile retrieval and updates.
- Implemented delivery-address updates and account deactivation.
- Added active-customer and administrator-role authorization checks.
- Returned `CustomerPublic` from API operations so password hashes are not exposed.
- Added duplicate-email handling with HTTP 409 responses.
- Fixed explicit-null profile updates after peer review so invalid values return HTTP 422 before persistence.
- Added OpenAPI, service, API, authentication, authorization, and integration tests.

### Pull Request

- PR #29: Customer accounts and authentication.

### Issue

- Issue #28, linked from PR #29 using `Closes #28`.

### Commits

- `4d3dfa6`: Implement customer accounts and authentication.
- `9af0a5b`: Reject null customer updates.

### Files Modified

- `app/api/dependencies/__init__.py`
- `app/api/dependencies/auth.py`
- `app/api/routes/customers.py`
- `app/core/config.py`
- `app/main.py`
- `app/schemas/auth.py`
- `app/schemas/customer.py`
- `app/services/auth_service.py`
- `app/services/customer_service.py`
- `tests/conftest.py`
- `tests/test_auth_service.py`
- `tests/test_customer_service.py`
- `tests/test_customers.py`
- `README.md`
- `PROVENANCE.md`

### Testing Performed

- Verified registration hashes passwords and never returns password hashes.
- Verified valid login returns a bearer token and public customer data.
- Verified incorrect passwords, malformed tokens, expired tokens, and deactivated customers are rejected.
- Verified customer profile retrieval, updates, address changes, and deactivation.
- Verified customer and administrator role restrictions.
- Verified duplicate-email registration and updates do not modify stored JSON.
- Verified explicit `null` values for required profile fields return HTTP 422 without modifying stored JSON.
- Added a multi-subsystem registration -> login -> profile -> restaurant-menu test.
- Verified customer/authentication OpenAPI schemas do not expose `password_hash`.
- Ran the complete suite successfully with 236 tests at the M2 evidence baseline.

### AI Assistance

- **Label:** AI-ASSISTED
- **Tool:** ChatGPT/Codex
- **Purpose:** Used AI to help interpret M2 requirements, plan the customer/authentication architecture, review code, diagnose issues, strengthen validation and tests, and assist with Git/GitHub workflow.
- **Influence:** AI guidance assisted with the service and dependency boundaries, password/token security review, error handling, regression testing, and the explicit-null peer-review fix. I reviewed and understood the implementation and made the final implementation decisions.

### Evidence

- PR #29 was reviewed and merged into `main`.
- The peer-review finding about explicit-null updates was addressed in commit `9af0a5b`.
- Representative regression test: `tests/test_customers.py::test_explicit_null_update_returns_422_without_changing_data`.
- Representative integration test: `tests/test_customers.py::test_integrated_registration_login_profile_and_menu_flow`.

## Entry — M2 Member 3 (Cart, Checkout, and Order APIs)

- **Student(s):** Jay
- **Artifact:** `app/api/routes/carts.py`, `app/api/routes/checkout.py`, `app/api/routes/orders.py`, `app/services/cart_service.py`, `app/services/checkout_service.py`, `app/main.py`, `tests/conftest.py`, `tests/test_carts.py`, `tests/test_cart_service.py`, `tests/test_checkout.py`, and `tests/test_checkout_service.py`
- **Label:** AI-ASSISTED
- **AI tool:** ChatGPT
- **Purpose:** Used ChatGPT to help interpret the Cart, Checkout, and Order API requirements, plan the implementation, review the route and service-layer design, testing issues and assist with Git/GitHub workflow.
- **Influence:** AI guidance assisted with implementing authenticated cart operations, cart validation and business rules, checkout validation and order creation, customer-specific order retrieval, API error handling, and automated test coverage. I reviewed/understood then made final implementation decisions, and performed the integration and testing.
- **Validation:** Ran the complete automated pytest suite and verified that all 236 tests passed. Tests covered cart operations, authentication and authorization, cart business rules, checkout validation, order creation, persistence, and customer-specific order retrieval.
- **PR or commit:** PR #30 — Implement Cart, Checkout, and Order APIs.

## Entry — M2 Member 4 (Customer Frontend Workflow)

### Student

- **Name:** Hayden Lin
- **GitHub:** haydakiwi

### Contributions

- Implemented complete customer-facing frontend workflow.
- Added customer registration form and backend integration.
- Added customer login form and authentication integration.
- Implemented restaurant browsing and restaurant detail views.
- Implemented menu display and Add To Cart functionality.
- Added shopping cart integration with backend APIs.
- Added checkout workflow integration.
- Added order history display and rendering.
- Added frontend error handling and user feedback.
- Added registration field validation.
- Added safe HTML escaping for API-provided values.
- Added empty-cart handling and unavailable-item handling.

### Pull Requests

- PR #32: Add customer registration and login frontend integration.
- PR #33: Complete customer frontend workflow.

### Issue

- Issue #34: Customer Frontend Workflow Integration.

### Files Modified

- `frontend/index.html`
- `frontend/app.js`

### Testing Performed

- Registered customer accounts through the frontend UI.
- Logged in using the frontend authentication flow.
- Browsed restaurants and menus.
- Added items to cart.
- Loaded and viewed cart contents.
- Completed checkout flow.
- Viewed order history.
- Verified validation and error-handling behavior.

### Evidence

- Reviewed PR #33 with feedback addressed.
- CI checks passing on Python 3.11 and Python 3.12.
- Linked work item: Issue #34.
- Review-response commits `eae1452` and `dab1ffd`.

Milestone #3

## Entry — M3 Roles, Authorization, Reports, and Dependency Wiring

### Student

- **Name:** Shukan
- **GitHub:** Shukan1712

### Contributions

- Expanded the role model with `delivery_manager` while preserving customer,
  restaurant-owner, and administrator roles.
- Added active demo accounts for the restaurant-owner and delivery-manager
  roles using the existing PBKDF2-SHA256 seed password.
- Added restaurant `owner_id` data and validation for active owner accounts.
- Restricted restaurant creation to administrators.
- Restricted restaurant/menu updates to administrators or the assigned owner.
- Kept all customer-facing restaurant and menu reads public.
- Implemented admin-only revenue, top-item, and order-status reports.
- Documented delivered-only revenue, subtotal-based revenue, cancelled-order
  exclusion, snapshot-based item counts, empty results, and deterministic ties.
- Centralized repository and service construction behind injectable FastAPI
  dependencies.
- Updated OpenAPI descriptions, demo-account documentation, and automated tests.

### Files Modified or Added

- `app/api/dependencies/auth.py`
- `app/api/dependencies/services.py`
- `app/api/routes/customers.py`
- `app/api/routes/restaurants.py`
- `app/api/routes/carts.py`
- `app/api/routes/checkout.py`
- `app/api/routes/orders.py`
- `app/api/routes/reports.py`
- `app/schemas/customer.py`
- `app/schemas/restaurant.py`
- `app/schemas/report.py`
- `app/services/restaurant_service.py`
- `app/services/report_service.py`
- `data/customers.json`
- `data/restaurants.json`
- `tests/test_management_authorization.py`
- `tests/test_report_service.py`
- `tests/test_reports.py`
- `README.md`

### Testing Performed

- Verified the four-role authorization matrix for restaurant creation,
  restaurant/menu management, and all report endpoints.
- Verified missing authentication returns HTTP 401 and wrong role/ownership
  returns HTTP 403.
- Verified an assigned owner can update only their own restaurant/menu and an
  administrator can manage every restaurant.
- Verified reports are read-only, handle empty data, exclude cancelled orders,
  count delivered revenue only, use order-item snapshots, validate limits, and
  apply deterministic tie ordering.
- Ran the complete suite on Python 3.12 with 292 tests passing at this branch
  baseline.

### AI Assistance

- **Label:** AI-ASSISTED
- **Tool:** ChatGPT/Codex
- **Purpose:** Used AI to compare the M3 plan with the repository, plan the
  authorization/reporting boundaries, implement and review code, design the
  role matrix and report tests, and assist with Git workflow.
- **Influence:** AI guidance assisted with dependency-injection structure,
  ownership enforcement, report rules, deterministic sorting, and test
  coverage. I reviewed the implementation, verified the behavior, and retain
  responsibility for the final design decisions.

### Evidence

- Working branch: `codex/m3-shukan-auth-reports`.
- Issues: #67 (roles/demo accounts), #68 (management authorization),
  #69 (reports), and #70 (dependency wiring).
- Pull request: PR #71, `M3: add roles, ownership authorization, reports, and dependency wiring`.
- Representative tests:
  `tests/test_management_authorization.py`,
  `tests/test_report_service.py`, and `tests/test_reports.py`.

## Entry — M3 Frontend, Staff Screens, and Dockerized Release

### Student

- **Name:** Janhvi
- **GitHub:** janhvibohra-oss

### Contributions

- Fixed the cart +/− quantity bug: the shared request helper replaced caller
  headers instead of merging them, so PATCH requests lost `Content-Type` and
  returned 422 silently. Added a shared API client (`frontend/api.js`) with
  readable errors, regression tests (`node:test`), and a CI job for them.
- Rebuilt the customer frontend as one page of ordered steps (sign in →
  restaurant → dishes → order review → order status) with role-checked
  sign-in for the four M3 role groups (the backend role always decides),
  account editing, and account deactivation.
- Added the admin reports screen and the restaurant-manager screen (open/close,
  delivery fee/time, dish price and availability, add dish).
- Added the delivery-manager screen (ready orders, create delivery, assign
  driver, dispatch, complete), the restaurant owner's incoming-order queue
  (accept → preparing → ready), and the customer's live tracker with
  cancellation for eligible orders.
- Added the separate frontend Docker image (nginx serving the frontend and
  proxying API routes to the backend), a two-service `docker-compose.yml` with
  fixed image names and all environment variables, and scripts to build the
  release `.tar` files and verify them the way the TA will run them.
- Found and fixed release defects: the redesign stylesheet missing from #72,
  a font file corrupted by being saved as text, and `.dockerignore` rules that
  let old release `.tar` files and caches into the backend image.
- Reviewed PR #73 (order/delivery lifecycle) and requested the seeded drivers
  and the delivery-manager order listing that the demo needed.

### Files Modified or Added

- `frontend/api.js`
- `frontend/app.js`
- `frontend/index.html`
- `frontend/styles.css`
- `frontend/fonts/bricolage-grotesque.woff2`, `frontend/fonts/OFL.txt`
- `frontend/tests/api.test.js`
- `.github/workflows/ci.yml`
- `Dockerfile.frontend`
- `nginx/default.conf`
- `docker-compose.yml`
- `scripts/build-docker-release.sh`
- `scripts/verify-docker-release.sh`
- `.gitignore`
- `.dockerignore`

### Testing Performed

- Frontend unit tests: `node --test frontend/tests/*.test.js` (5 passing),
  including a regression test for the header-merge bug.
- Backend suite unchanged and passing after each PR (327 tests at the last
  frontend PR) on Python 3.11 and 3.12 in CI.
- Browser walkthroughs (headless Chrome, desktop and mobile widths) on copies of
  the seed data for: customer ordering, wrong-role sign-in refusal,
  address change (old order keeps its address), price change (old order keeps
  its price), unavailable dish, cancellation, the full fulfilment flow
  (owner → dispatcher → delivered → admin revenue), and account deactivation.
- Docker release: built both images on macOS (Docker Desktop, linux/amd64),
  then ran `scripts/verify-docker-release.sh`, which loads the two `.tar` files
  into an empty folder with only `docker-compose.yml` and checks the page,
  stylesheet, font, API and docs through the frontend, demo data, and login
  for all four demo roles: ALL CHECKS PASSED (15/15).

### AI Assistance

- **Label:** AI-ASSISTED
- **Tool:** Claude (Anthropic)
- **Purpose:** Used AI to compare the M3 requirements with the repository and
  plan the work split and Issues, write most of the frontend, Docker, and
  script code, review a teammate's PR, debug failures, and draft Issue/PR text.
- **Influence:** Most of the code in the files above was assisted by the AI from
  my requirements and feedback (for example, the step-by-step layout and the
  login options). I decided what to build, wrote the code into the repo,
  ran the tests, built and verified the Docker images on my own machine, and
  made the commits, PRs, and merge decisions. The AI could not build Docker
  images in its environment; the image build and `.tar` verification evidence
  comes from my machine.

### Evidence

- Pull requests: #66 (cart quantity fix), #72 (step-by-step frontend),
  #78 (admin reports and restaurant manager screens),
  #79 (frontend Docker image and compose), #80 (delivery manager screen,
  order queue, tracker, font fix), #82 (`.dockerignore` release fix).
- Issues: parent frontend Issue and its sub-issues (#64, #75, #76, #77, and the
  `.dockerignore` bug Issue).
- Representative checks: `frontend/tests/api.test.js`,
  `scripts/verify-docker-release.sh`.