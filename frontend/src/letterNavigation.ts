export function confirmLetterExit() {
  return !document.querySelector('#tkeditor[data-unsaved="true"]') ||
    window.confirm('Discard unsaved letter changes and leave?')
}
