# WebSocket API Documentation

This document details the WebSocket communication protocol for the Delivery App.

## 📌 Global Message Structure

### Incoming (Client → Server)
Every message sent from the client must follow this structure:
```json
{
    "messageType": "TYPE_NAME",
    "payload": { ... },
    "requestId": "unique_request_id" // Recommended for tracking acknowledgments
}
```

### Outgoing (Server → Client)
The server responds with standard acknowledgments or specific data updates:

#### **Standard Acknowledgments**
- **`ACK_SUCCESS`**: Confirms a request was processed.
- **`ACK_ERROR`**: Indicates a failure in processing.

**Example:**
```json
{
    "messageType": "ACK_SUCCESS",
    "payload": {
        "originalRequestId": "req_123",
        "message": "Action completed"
    }
}
```

---

## 🚴 Driver WebSocket API
**Endpoint**: `ws/driver/`
**Auth**: Header `Authorization: Token <key>`

### **1. Incoming Messages (Client → Server)**

| Message Type | Payload Fields | Description |
|--------------|----------------|-------------|
| `DRIVER_LOCATION_UPDATE` | `latitude`, `longitude` | Updates driver's current position and broadcasts to customers. |
| `DRIVER_ACCEPT_ORDER` | `orderId` | Accepts an assigned order. Triggers `ORDER_ACCEPTED_DETAILS`. |
| `DRIVER_REJECT_ORDER` | `orderId`, `reason` (opt) | Rejects an assigned order. |
| `DRIVER_ORDER_PICKUP` | `orderId` | Confirms order has been picked up from the business. |
| `DRIVER_DELIVERY_COMPLETE` | `orderId`, `confirmationCode` | Completes the delivery using the customer's code. |
| `DRIVER_STATUS_UPDATE` | `status` (`AVAILABLE` or `OFFLINE`) | Manually changes driver's availability. |

### **2. Outgoing Messages (Server → Client)**

| Message Type | Payload Details | Trigger |
|--------------|-----------------|---------|
| `DRIVER_STATUS_RESTORE` | `status`, `phase`, `payload` (Order Details) | Sent on connection if a driver is mid-order. |
| `ORDER_ASSIGNMENT_REQUEST` | Full order data, payout, estimates. | Sent when a new order is assigned to the driver. |
| `ORDER_ACCEPTED_DETAILS` | Full order, customer, and business details. | Sent immediately after a driver accepts an order. |
| `ORDER_READY_FOR_PICKUP` | `orderId`, `businessName`, etc. | Sent when the business marks an order as ready. |
| `DRIVER_STATUS_UPDATE` | `driverId`, `status`, `phase` (opt) | Sent whenever status or assignment phase changes. |
| `DRIVER_FORCE_OFFLINE` | `reason` | Administrative force-disconnect. |

---

## 👤 Customer WebSocket API
**Endpoint**: `ws/customer/`
**Auth**: Header `Authorization: Token <key>`

### **1. Incoming Messages (Client → Server)**

| Message Type | Payload Fields | Description |
|--------------|----------------|-------------|
| `SUBSCRIBE_ORDER` | `orderId` | Switches focus to a specific order. Triggers `LIVE_DRIVER_STATUS`. |
| `REQUEST_ORDER_STATUS` | None | Explicitly requests current status of the tracked order. |
| `REQUEST_DRIVER_LOCATION` | None | Explicitly requests the last known driver location. |

### **2. Outgoing Messages (Server → Client)**

| Message Type | Payload Details | Trigger |
|--------------|-----------------|---------|
| `ORDER_STATUS_UPDATE` | `orderId`, `status`, `previousStatus`, `isAssigned`, `timestamp` | Real-time update for any order status change. |
| `DRIVER_ACCEPTED_ORDER` | `orderId`, `driver: {name, phoneNumber, status}`, `timestamp` | Sent when a driver accepts the order. |
| `LIVE_DRIVER_STATUS` | `status`, `currentLocation`, `eta` | Sent immediately upon connection/subscription. |
| `LIVE_DRIVER_LOCATION_UPDATE` | `driverId`, `latitude`, `longitude`, `timestamp` | Real-time broadcast whenever the driver moves. |

---

## 🏢 Business Staff WebSocket API
**Endpoint**: `ws/business/<business_id>/`
**Auth**: Header `Authorization: Token <key>`

### **1. Incoming Messages (Client → Server)**
*Currently strictly for receiving notifications. Handlers for manual status overrides can be added here.*

### **2. Outgoing Messages (Server → Client)**

| Message Type | Payload Details | Trigger |
|--------------|-----------------|---------|
| `NEW_ORDER_ALERT` | `orderId`, `customerName`, `totalAmount`, `itemsCount` | Sent the moment a new order is created (Status: `PENDING`). |
| `ORDER_STATUS_UPDATE` | `orderId`, `status`, `previousStatus`, `isAssigned`, `timestamp` | Real-time update for any order status change. |
| `DRIVER_ACCEPTED_ORDER` | `orderId`, `driver: {name, phoneNumber, status}`, `timestamp` | Sent when a driver accepts the order. |

