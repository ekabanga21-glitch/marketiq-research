import { createContext, useCallback, useContext } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { useApi, errorMessage } from "@/lib/api";
import { useTheme } from "@/context/ThemeContext";
import { useEffect } from "react";

const WorkspaceContext = createContext(null);

export function WorkspaceProvider({ children }) {
  const api = useApi();
  const qc = useQueryClient();
  const { setTheme } = useTheme();

  const me = useQuery({ queryKey: ["me"], queryFn: async () => (await api.get("/me")).data, retry: false });
  const owner = me.isSuccess;
  const prefs = useQuery({ queryKey: ["preferences"], queryFn: async () => (await api.get("/preferences")).data, enabled: owner });
  const status = useQuery({ queryKey: ["system-status"], queryFn: async () => (await api.get("/system/status")).data, enabled: owner, refetchInterval: 120000 });

  useEffect(() => { if (prefs.data?.theme) setTheme(prefs.data.theme); }, [prefs.data?.theme, setTheme]);
  // Signing out unmounts this provider: drop every cached private query.
  useEffect(() => () => qc.clear(), [qc]);

  const savePreferences = useCallback(async (patch, { silent = false } = {}) => {
    const previous = qc.getQueryData(["preferences"]);
    qc.setQueryData(["preferences"], { ...previous, ...patch });
    try {
      const { data } = await api.put("/preferences", patch);
      qc.setQueryData(["preferences"], data);
      qc.invalidateQueries({ queryKey: ["usage"] });
      if (!silent) toast.success("Settings saved");
      return data;
    } catch (err) {
      qc.setQueryData(["preferences"], previous);
      toast.error(errorMessage(err));
      throw err;
    }
  }, [api, qc]);

  const value = {
    api, me, prefs: prefs.data, prefsLoading: prefs.isLoading, prefsError: prefs.isError, refetchPrefs: prefs.refetch, status: status.data, savePreferences,
    timeZone: prefs.data?.time_zone || "UTC", locale: prefs.data?.number_locale || "en-US",
  };
  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export const useWorkspace = () => useContext(WorkspaceContext);
