import { createBrowserRouter, RouterProvider } from "react-router";
import { AppProvider } from "./state/AppState.jsx";
import Layout from "./components/Layout.jsx";
import Today from "./pages/Today.jsx";
import Chat from "./pages/Chat.jsx";
import Tasks from "./pages/Tasks.jsx";
import Status from "./pages/Status.jsx";
import Settings from "./pages/Settings.jsx";
import NotFound from "./pages/NotFound.jsx";

const router = createBrowserRouter([
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <Today /> },
      { path: "chat", element: <Chat /> },
      { path: "tasks", element: <Tasks /> },
      { path: "status", element: <Status /> },
      { path: "settings", element: <Settings /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);

export default function App() {
  return (
    <AppProvider>
      <RouterProvider router={router} />
    </AppProvider>
  );
}
