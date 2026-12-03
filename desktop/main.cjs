const { app, BrowserWindow, shell } = require("electron");

const portalUrl = new URL(
  process.env.CYB_STAFF_PORTAL_URL || "https://staff.cybaltec.com"
);
if (!["http:", "https:"].includes(portalUrl.protocol)) {
  throw new Error("CYB_STAFF_PORTAL_URL must use HTTP or HTTPS.");
}
const portalOrigin = portalUrl.origin;
const loginUrl = new URL("/login/", portalOrigin).toString();

let portalWindow;

function openDestination(destination) {
  let url;
  try {
    url = new URL(destination);
  } catch (error) {
    console.error("Blocked invalid portal navigation.", error);
    return;
  }

  if (!["http:", "https:"].includes(url.protocol)) {
    return;
  }

  if (url.origin === portalOrigin && portalWindow) {
    portalWindow.loadURL(url.toString()).catch((error) => {
      console.error("Could not open staff portal page.", error);
    });
    return;
  }

  shell.openExternal(url.toString()).catch((error) => {
    console.error("Could not open external link.", error);
  });
}

function createPortalWindow() {
  portalWindow = new BrowserWindow({
    width: 1180,
    height: 820,
    minWidth: 520,
    minHeight: 480,
    alwaysOnTop: true,
    backgroundColor: "#0b1628",
    webPreferences: {
      partition: "persist:cybaltec-staff-portal",
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  portalWindow.setAlwaysOnTop(true, "floating");
  portalWindow.webContents.setWindowOpenHandler(({ url }) => {
    openDestination(url);
    return { action: "deny" };
  });
  portalWindow.webContents.on("will-navigate", (event, destination) => {
    let url;
    try {
      url = new URL(destination);
    } catch (error) {
      event.preventDefault();
      console.error("Blocked invalid portal navigation.", error);
      return;
    }
    if (url.origin !== portalOrigin) {
      event.preventDefault();
      openDestination(destination);
    }
  });
  portalWindow.webContents.on(
    "did-fail-load",
    (_event, errorCode, errorDescription, validatedURL, isMainFrame) => {
      if (isMainFrame) {
        console.error(
          `Could not load ${validatedURL}: ${errorDescription} (${errorCode})`
        );
      }
    }
  );
  portalWindow.on("closed", () => {
    portalWindow = null;
  });

  portalWindow.loadURL(loginUrl).catch((error) => {
    console.error("Could not open the Cybaltec staff portal.", error);
  });
}

app.setName("Cybaltec Staff Portal");
app.whenReady().then(() => {
  createPortalWindow();
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createPortalWindow();
    }
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});
