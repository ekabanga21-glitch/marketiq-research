import { Bell, CheckCheck } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useWorkspace } from "@/context/WorkspaceContext";
import { formatTimestamp } from "@/lib/format";

export function NotificationsPopover() {
  const { api, timeZone } = useWorkspace();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["notifications"], queryFn: async () => (await api.get("/notifications")).data, refetchInterval: 60000 });
  const unread = data?.unread || 0;

  const markRead = async (id) => { await api.post(`/notifications/${id}/read`); qc.invalidateQueries({ queryKey: ["notifications"] }); };
  const markAll = async () => { await api.post("/notifications/read-all"); qc.invalidateQueries({ queryKey: ["notifications"] }); };

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="icon" className="relative h-8 w-8 text-mq-muted hover:text-mq-text" data-testid="notifications-trigger-button"
          aria-label={`Notifications, ${unread} unread`}>
          <Bell className="h-4 w-4" />
          {unread > 0 && (
            <span className="absolute right-1 top-1 flex h-3.5 min-w-3.5 items-center justify-center rounded-full bg-mq-accent px-0.5 font-mono text-[9px] text-white" data-testid="notifications-unread-count">
              {unread}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 p-0" data-testid="notifications-panel">
        <div className="flex items-center justify-between border-b border-mq-line px-3 py-2">
          <span className="mq-eyebrow">Notifications · in-app</span>
          <Button variant="ghost" size="sm" className="h-6 px-2 text-xs" disabled={!unread} onClick={markAll} data-testid="notifications-mark-all-read">
            <CheckCheck className="mr-1 h-3 w-3" /> Mark all read
          </Button>
        </div>
        <div className="max-h-80 overflow-y-auto">
          {!data?.items?.length && <p className="px-3 py-6 text-center text-xs text-mq-muted" data-testid="notifications-empty">No notifications yet.</p>}
          {data?.items?.map((n) => (
            <button key={n.id} type="button" onClick={() => !n.read && markRead(n.id)} data-testid={`notification-item-${n.id}`}
              className={`block w-full border-b border-mq-line px-3 py-2 text-left transition-colors last:border-0 hover:bg-mq-hover ${n.read ? "opacity-60" : ""}`}>
              <div className="flex items-center gap-2">
                {!n.read && <span className="h-1.5 w-1.5 rounded-full bg-mq-accent" aria-label="Unread" />}
                <span className="text-xs font-medium">{n.title}</span>
              </div>
              <p className="mt-0.5 text-xs text-mq-muted">{n.body}</p>
              <p className="mq-num mt-1 text-[10px] text-mq-muted">{formatTimestamp(n.created_at, timeZone)}</p>
            </button>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}
