import { useEffect, useId, useRef, useState } from "react";

/**
 * ARIA 1.2 combobox with a listbox popup (DESIGN.md 9.17).
 * - `value` / `onInput`: the text in the input.
 * - `options`: [{key, label, sub, meta}] already filtered by the parent.
 * - `onPick(option)`: Enter or click on an option.
 * - `statusRow`: a node shown in the popup instead of options (Searching…, No results, error).
 * Arrow Up/Down move, Enter picks, Escape closes, Tab leaves.
 */
export default function Combobox({ id, value, onInput, options, onPick, statusRow, inputProps = {}, minChars = 0, footer }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const listId = useId();
  const listRef = useRef(null);
  const wrapRef = useRef(null);

  const showPopup = open && value.trim().length >= minChars && (options.length > 0 || !!statusRow);

  useEffect(() => {
    setActive(-1);
  }, [options]);

  useEffect(() => {
    if (active < 0 || !listRef.current) return;
    const el = listRef.current.querySelector(`[data-index="${active}"]`);
    el?.scrollIntoView({ block: "nearest" });
  }, [active]);

  useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => {
      if (!wrapRef.current?.contains(e.target)) setOpen(false);
    };
    document.addEventListener("pointerdown", onDown);
    return () => document.removeEventListener("pointerdown", onDown);
  }, [open]);

  const pick = (opt) => {
    setOpen(false);
    setActive(-1);
    onPick(opt);
  };

  const onKeyDown = (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      if (options.length) setActive((a) => (a + 1) % options.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      if (options.length) setActive((a) => (a <= 0 ? options.length - 1 : a - 1));
    } else if (e.key === "Enter") {
      if (showPopup && active >= 0 && options[active]) {
        e.preventDefault();
        pick(options[active]);
      } else if (showPopup && options.length === 1) {
        e.preventDefault();
        pick(options[0]);
      }
    } else if (e.key === "Escape") {
      if (open) {
        e.preventDefault();
        e.stopPropagation();
        setOpen(false);
        setActive(-1);
      }
    } else if (e.key === "Tab") {
      setOpen(false);
    }
  };

  return (
    <div className="combo" ref={wrapRef}>
      <input
        id={id}
        className="input"
        role="combobox"
        aria-expanded={showPopup}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showPopup && active >= 0 ? `${listId}-${active}` : undefined}
        autoComplete="off"
        spellCheck={false}
        value={value}
        onChange={(e) => {
          onInput(e.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onClick={() => setOpen(true)}
        onKeyDown={onKeyDown}
        {...inputProps}
      />
      <div className="combo-popup" hidden={!showPopup}>
        <ul className="combo-list" role="listbox" id={listId} ref={listRef} aria-label={inputProps["aria-label"] || "Results"}>
          {statusRow ? (
            <li className="combo-status" role="presentation">
              {statusRow}
            </li>
          ) : (
            options.map((opt, i) => (
              <li
                key={opt.key}
                id={`${listId}-${i}`}
                data-index={i}
                role="option"
                aria-selected={i === active}
                className={`combo-option${i === active ? " is-active" : ""}`}
                onPointerDown={(e) => e.preventDefault()}
                onClick={() => pick(opt)}
                onPointerMove={() => setActive(i)}
              >
                <span className="combo-main">
                  <span className="combo-label">{opt.label}</span>
                  {opt.sub ? <span className="combo-sub">{opt.sub}</span> : null}
                </span>
                {opt.meta ? <span className="combo-meta">{opt.meta}</span> : null}
              </li>
            ))
          )}
          {footer && !statusRow ? (
            <li className="combo-status" role="presentation">
              {footer}
            </li>
          ) : null}
        </ul>
      </div>
    </div>
  );
}
