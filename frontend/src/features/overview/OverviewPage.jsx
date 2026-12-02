import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { DndContext, KeyboardSensor, PointerSensor, closestCenter, useSensor, useSensors } from "@dnd-kit/core";
import { SortableContext, arrayMove, rectSortingStrategy, sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import { LayoutGrid, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";
import { WIDGETS } from "@/features/overview/widgets";
import { WidgetCard } from "@/features/overview/WidgetCard";

function ManageWidgets({ widgets, onToggle }) {
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="secondary" size="sm" className="h-8 text-xs" data-testid="overview-manage-widgets-button">
          <LayoutGrid className="mr-1.5 h-3.5 w-3.5" /> Manage widgets
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-72 p-2" data-testid="manage-widgets-panel">
        <p className="mq-eyebrow px-1 pb-2">Show or hide widgets</p>
        {widgets.map((w) => (
          <label key={w.id} className="flex cursor-pointer items-center gap-2 rounded-[3px] px-1 py-1.5 text-xs hover:bg-mq-hover">
            <Checkbox checked={w.visible} onCheckedChange={() => onToggle(w.id)} data-testid={`manage-widget-toggle-${w.id}`} />
            <span className="flex-1">{WIDGETS[w.id]?.title}</span>
            <span className="font-mono text-[9px] text-mq-muted">P{WIDGETS[w.id]?.phase}</span>
          </label>
        ))}
      </PopoverContent>
    </Popover>
  );
}

export default function OverviewPage() {
  const { api } = useWorkspace();
  const qc = useQueryClient();
  const { data, isLoading, isError, refetch } = useQuery({ queryKey: ["layout"], queryFn: async () => (await api.get("/dashboard/layout")).data });
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 4 } }), useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }));

  const widgets = data?.widgets || [];
  const visible = widgets.filter((w) => w.visible && WIDGETS[w.id]);

  const persist = async (next) => {
    const previous = data;
    qc.setQueryData(["layout"], { widgets: next, is_default: false });
    try { await api.put("/dashboard/layout", { widgets: next }); }
    catch (err) { qc.setQueryData(["layout"], previous); toast.error(errorMessage(err)); }
  };

  const toggle = (id) => persist(widgets.map((w) => (w.id === id ? { ...w, visible: !w.visible } : w)));
  const reorderVisible = (fromId, toId) => {
    const from = widgets.findIndex((w) => w.id === fromId);
    const to = widgets.findIndex((w) => w.id === toId);
    if (from >= 0 && to >= 0 && from !== to) persist(arrayMove(widgets, from, to));
  };
  const move = (id, dir) => {
    const i = visible.findIndex((w) => w.id === id);
    const target = visible[i + dir];
    if (target) reorderVisible(id, target.id);
  };
  const reset = async () => {
    try { const res = await api.delete("/dashboard/layout"); qc.setQueryData(["layout"], res.data); toast.success("Layout restored to default"); }
    catch (err) { toast.error(errorMessage(err)); }
  };

  return (
    <div className="space-y-4" data-testid="overview-workspace">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="mq-eyebrow">Intelligence · Overview</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight sm:text-2xl">Market Overview</h1>
          <p className="mt-1 text-xs text-mq-muted">Widgets show honest empty states until their data phase is built. Nothing here is simulated.</p>
        </div>
        <div className="flex items-center gap-2">
          <ManageWidgets widgets={widgets} onToggle={toggle} />
          <Button variant="ghost" size="sm" className="h-8 text-xs" onClick={reset} disabled={data?.is_default} data-testid="overview-reset-layout-button">
            <RotateCcw className="mr-1.5 h-3.5 w-3.5" /> Reset layout
          </Button>
        </div>
      </div>

      {isLoading && <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">{[...Array(8)].map((_, i) => <Skeleton key={i} className="h-44" />)}</div>}
      {isError && (
        <div className="mq-panel p-4 text-sm" data-testid="overview-error">
          Could not load the dashboard layout. <button className="text-mq-accent underline" onClick={() => refetch()}>Retry</button>
        </div>
      )}
      {!isLoading && !isError && visible.length === 0 && (
        <div className="mq-panel p-6 text-sm text-mq-muted" data-testid="overview-all-hidden">All widgets are hidden. Use “Manage widgets” or “Reset layout” to restore them.</div>
      )}

      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={({ active, over }) => over && reorderVisible(active.id, over.id)}>
        <SortableContext items={visible.map((w) => w.id)} strategy={rectSortingStrategy}>
          <div className="grid grid-flow-row-dense grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
            {visible.map((w, i) => (
              <WidgetCard key={w.id} id={w.id} def={WIDGETS[w.id]} index={i} total={visible.length} onHide={toggle} onMove={move} />
            ))}
          </div>
        </SortableContext>
      </DndContext>
    </div>
  );
}
