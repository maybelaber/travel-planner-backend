# Travel Planner Application

## How to Run

Since this project is split into two repositories (Backend & Frontend), please follow these steps:

1. Clone this repository (Backend):

```bash
   git clone https://github.com/maybelaber/travel-planner-backend.git
   cd travel-planner-backend
```

2. Clone the Frontend repository into a folder named `frontend` next to it (optional if running locally via npm, but required for full docker structure if paths are relative):
   - Frontend Repo: https://github.com/maybelaber/travel-planner-frontend.git

3. Run with Docker:

```bash
   docker-compose up --build

```

## API Documentation

Swagger documentation is available at `http://localhost:8000/docs`.

## Example Artwork IDs for Testing

For testing, use these Artwork IDs: 27992 (La Grande Jatte), 111628 (Nighthawks), 6565 (The Old Guitarist).
