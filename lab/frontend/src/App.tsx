import { TopBar } from './components/layout/TopBar';
import { SidebarLeft } from './components/layout/SidebarLeft';
import { SidebarRight } from './components/layout/SidebarRight';
import { AmbientGlow } from './components/layout/AmbientGlow';
import { ChatCanvas } from './components/chat/ChatCanvas';

export default function App() {
  return (
    <div className="h-screen w-screen flex flex-col bg-bg-primary text-fg-primary overflow-hidden relative">
      <AmbientGlow />
      <TopBar />
      <div className="flex-1 flex overflow-hidden">
        <SidebarLeft />
        <ChatCanvas />
        <SidebarRight />
      </div>
    </div>
  );
}