import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { isLoggedIn } from "./api/client";
import LoginPage from "./pages/LoginPage";
import Dashboard from "./pages/Dashboard";
import "./styles.css";

function App() {
  const [authed, setAuthed] = useState(isLoggedIn());
  if (!authed) return <LoginPage onLoggedIn={() => setAuthed(true)} />;
  return <Dashboard onLogout={() => setAuthed(false)} />;
}

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
  </StrictMode>
);
