const PlaceholderView = { template: "<div></div>" };

export const routes = [
  {
    path: "/",
    name: "home",
    component: PlaceholderView,
    meta: { requiresAuth: true },
  },
  {
    path: "/login",
    name: "login",
    component: PlaceholderView,
    meta: { guestOnly: true },
  },
  {
    path: "/forgot-password",
    name: "forgot-password",
    component: PlaceholderView,
    meta: { guestOnly: true },
  },
  {
    path: "/reset-password",
    name: "reset-password",
    component: PlaceholderView,
    meta: { guestOnly: true },
  },
  {
    path: "/profile",
    name: "profile",
    component: PlaceholderView,
    meta: { requiresAuth: true },
  },
  {
    path: "/agents",
    name: "agents",
    component: PlaceholderView,
    meta: { requiresAuth: true, roles: ["ADMIN"] },
  },
  {
    path: "/teams",
    name: "teams",
    component: PlaceholderView,
    meta: { requiresAuth: true, roles: ["ADMIN", "AGENT"] },
  },
  {
    path: "/unauthorized",
    name: "unauthorized",
    component: PlaceholderView,
    meta: { requiresAuth: false },
  },
];

export default routes;
