import React, { createContext, lazy, Suspense, useContext } from "react";

export const ChromeTheme = createContext<"dark" | "light">("dark");
const MetalFrame = lazy(() => import("./MetalSurfaces").then(m => ({ default: m.MetalFrame })));

class ChromeFallback extends React.Component<{ children: React.ReactNode; fallback: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}

type ChromeButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  metal?: "rect" | "circle";
};

function ChromeOutline({
  buttonRef, metal, ...props
}: ChromeButtonProps & { buttonRef: React.ForwardedRef<HTMLButtonElement> }) {
  const theme = useContext(ChromeTheme);
  const button = <button ref={buttonRef} {...props} />;
  const round = metal === "circle" || props.className?.includes("chrome-round");
  const classes = ["chrome-button-shell"];
  if (props.className?.includes("full-width")) classes.push("full-width");
  if (metal) classes.push("workspace-metal-button");

  return (
    <span className={classes.join(" ")}>
      <ChromeFallback fallback={button}>
        <Suspense fallback={button}>
          <MetalFrame theme={theme} round={round}>{button}</MetalFrame>
        </Suspense>
      </ChromeFallback>
    </span>
  );
}

export const ChromeButton = React.forwardRef<HTMLButtonElement, ChromeButtonProps>(
  ({ metal, ...props }, ref) => (
    metal || props.className?.includes("button-outline")
      ? <ChromeOutline buttonRef={ref} metal={metal} {...props} />
      : <button ref={ref} {...props} />
  ),
);
ChromeButton.displayName = "ChromeButton";
