import { Suspense } from "react";

import { Chat } from "./chat";

export default function WidgetPage() {
  return (
    <Suspense>
      <Chat />
    </Suspense>
  );
}
