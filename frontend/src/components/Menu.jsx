import { useEffect, useId, useRef, useState } from "react";
import { ICON } from "./ui.jsx";

/**
 * Menu button: an icon button that opens a list of actions (role="menu").
 * Arrow keys move, Home/End jump, Escape closes and returns focus, a click outside closes.
 * items: [{label, icon, onSelect, danger, divider}]
 */
export default function Menu({ icon: Icon, label, items, onButtonRef }) {
  const [open, setOpen] = useState(false);
  const buttonRef = useRef(null);
  const menuRef = useRef(null);
  const itemRefs = useRef([]);
  const id = useId();

  useEffect(() => {
    if (!open) return undefined;
    itemRefs.current[0]?.focus();
    const onDown = (e) => {
      if (!menuRef.current?.contains(e.target) && !buttonRef.current?.contains(e.target)) setOpen(false);
    };
    document.addEventListener("pointerdown", onDown);
    return () => document.removeEventListener("pointerdown", onDown);
  }, [open, buttonRef]);

  const close = (focusButton = true) => {
    setOpen(false);
    if (focusButton) buttonRef.current?.focus();
  };

  const onKeyDown = (e) => {
    const list = itemRefs.current.filter(Boolean);
    const i = list.indexOf(document.activeElement);
    if (e.key === "ArrowDown") {
      e.preventDefault();
      list[(i + 1) % list.length]?.focus();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      list[(i - 1 + list.length) % list.length]?.focus();
    } else if (e.key === "Home") {
      e.preventDefault();
      list[0]?.focus();
    } else if (e.key === "End") {
      e.preventDefault();
      list[list.length - 1]?.focus();
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      close();
    } else if (e.key === "Tab") {
      setOpen(false);
    }
  };

  let n = 0;
  return (
    <div className="menu-wrap">
      <button
        ref={(el) => {
          buttonRef.current = el;
          onButtonRef?.(el);
        }}
        type="button"
        className="icon-btn"
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        data-tip={open ? undefined : label}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" && !open) {
            e.preventDefault();
            setOpen(true);
          }
        }}
      >
        <Icon {...ICON} />
      </button>
      {open ? (
        <ul className="menu" role="menu" id={id} ref={menuRef} aria-label={label} onKeyDown={onKeyDown}>
          {items.map((item) => {
            const index = n++;
            const ItemIcon = item.icon;
            return (
              <li key={item.label} role="none" className={item.divider ? "menu-divided" : undefined}>
                <button
                  ref={(el) => (itemRefs.current[index] = el)}
                  type="button"
                  role="menuitem"
                  tabIndex={-1}
                  className={`menu-item${item.danger ? " is-danger" : ""}`}
                  onClick={() => {
                    close(!item.keepFocusAway);
                    item.onSelect();
                  }}
                >
                  {ItemIcon ? <ItemIcon size={16} strokeWidth={1.75} aria-hidden="true" /> : null}
                  <span>{item.label}</span>
                </button>
              </li>
            );
          })}
        </ul>
      ) : null}
    </div>
  );
}
