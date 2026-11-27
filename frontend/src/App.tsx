import { AppShell, Group, NavLink, Title, Text, ActionIcon, useMantineColorScheme } from "@mantine/core";
import { IconFileSpreadsheet, IconBook, IconMathFunction, IconChartBar, IconMoon, IconSun, IconFileImport } from "@tabler/icons-react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import ProjectsPage from "./pages/ProjectsPage";
import ProjectPage from "./pages/ProjectPage";
import VersionPage from "./pages/VersionPage";
import DictionariesPage from "./pages/DictionariesPage";
import CoefficientsPage from "./pages/CoefficientsPage";
import BenchmarksPage from "./pages/BenchmarksPage";
import ImportPage from "./pages/ImportPage";
import ImportWizard from "./pages/ImportWizard";

const NAV = [
  { to: "/", label: "Медиапланы", icon: IconFileSpreadsheet, match: (p: string) => p === "/" || p.startsWith("/projects") || p.startsWith("/versions") },
  { to: "/import", label: "Импорт МП", icon: IconFileImport },
  { to: "/dictionaries", label: "Справочники", icon: IconBook },
  { to: "/coefficients", label: "Коэффициенты", icon: IconMathFunction },
  { to: "/benchmarks", label: "Бенчмарки", icon: IconChartBar },
];

export default function App() {
  const { pathname } = useLocation();
  const { colorScheme, toggleColorScheme } = useMantineColorScheme();
  return (
    <AppShell header={{ height: 52 }} navbar={{ width: 210, breakpoint: "sm" }} padding="md">
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="xs">
            <Title order={3} c="indigo">MRKG</Title>
            <Text size="sm" c="dimmed">медиапланы</Text>
          </Group>
          <ActionIcon variant="subtle" onClick={toggleColorScheme} title="Светлая / тёмная тема">
            {colorScheme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}
          </ActionIcon>
        </Group>
      </AppShell.Header>
      <AppShell.Navbar p="xs">
        {NAV.map((n) => (
          <NavLink key={n.to} component={Link} to={n.to} label={n.label} leftSection={<n.icon size={18} />}
            active={n.match ? n.match(pathname) : pathname.startsWith(n.to)} />
        ))}
      </AppShell.Navbar>
      <AppShell.Main>
        <Routes>
          <Route path="/" element={<ProjectsPage />} />
          <Route path="/projects/:id" element={<ProjectPage />} />
          <Route path="/versions/:id" element={<VersionPage />} />
          <Route path="/import" element={<ImportPage />} />
          <Route path="/import/:id" element={<ImportWizard />} />
          <Route path="/dictionaries" element={<DictionariesPage />} />
          <Route path="/coefficients" element={<CoefficientsPage />} />
          <Route path="/benchmarks" element={<BenchmarksPage />} />
        </Routes>
      </AppShell.Main>
    </AppShell>
  );
}
