document.addEventListener("submit", (event) => {
  const button = event.submitter;
  //download forms stay on the page, so their buttons must keep working
  if (!button || event.target.method.toLowerCase() !== "post") {
    return;
  }
  button.disabled = true;
});
