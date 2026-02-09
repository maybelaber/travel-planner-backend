from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Field, SQLModel, Session, select, Relationship
from typing import Optional, List
from datetime import date
from database import create_db_and_tables, get_session, engine
from services import validate_artwork_exists, get_artwork_title

app = FastAPI(title="Travel Planner API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost",],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PlaceBase(SQLModel):
    project_id: int
    external_id: int
    notes: Optional[str] = None
    is_visited: bool = False


class Place(PlaceBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    project_id: Optional[int] = Field(default=None, foreign_key="project.id")
    project: Optional["Project"] = Relationship(back_populates="places")


class PlaceCreate(SQLModel):
    external_id: int
    notes: Optional[str] = None


class PlaceUpdate(SQLModel):
    notes: Optional[str] = None
    is_visited: Optional[bool] = None


class PlaceRead(SQLModel):
    id: int
    project_id: int
    external_id: int
    notes: Optional[str]
    is_visited: bool


class ProjectBase(SQLModel):
    name: str
    description: Optional[str] = None
    start_date: Optional[date] = None
    is_completed: bool = False


class Project(ProjectBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    places: List["Place"] = Relationship(
        back_populates="project", sa_relationship_kwargs={"cascade": "all, delete-orphan"})


class ProjectCreate(SQLModel):
    name: str
    description: Optional[str] = None
    start_date: Optional[date] = None
    places: List[PlaceCreate] = []


class ProjectUpdate(SQLModel):
    name: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[date] = None


class ProjectRead(SQLModel):
    id: int
    name: str
    description: Optional[str]
    start_date: Optional[date]
    is_completed: bool
    places_count: int = 0


@app.on_event("startup")
def on_startup():
    create_db_and_tables()


@app.get("/")
def read_root():
    return {"message": "Travel Planner API"}


@app.post("/projects/", response_model=ProjectRead)
async def create_project(project: ProjectCreate, session: Session = Depends(get_session)):
    if len(project.places) > 10:
        raise HTTPException(
            status_code=400,
            detail="Project cannot have more than 10 places"
        )

    external_ids_set = set()
    for place in project.places:
        if place.external_id in external_ids_set:
            raise HTTPException(
                status_code=400,
                detail=f"Duplicate place with external_id {place.external_id} in request"
            )
        external_ids_set.add(place.external_id)

        exists = await validate_artwork_exists(place.external_id)
        if not exists:
            raise HTTPException(
                status_code=400,
                detail=f"Artwork with external_id {place.external_id} does not exist in Art Institute API"
            )

    db_project = Project(
        name=project.name,
        description=project.description,
        start_date=project.start_date,
        is_completed=False
    )
    session.add(db_project)
    session.flush()

    for place in project.places:
        db_place = Place(
            project_id=db_project.id,
            external_id=place.external_id,
            notes=place.notes,
            is_visited=False
        )
        session.add(db_place)

    session.commit()
    session.refresh(db_project)

    result = ProjectRead(
        id=db_project.id,
        name=db_project.name,
        description=db_project.description,
        start_date=db_project.start_date,
        is_completed=db_project.is_completed,
        places_count=len(project.places)
    )
    return result


@app.get("/projects/", response_model=List[ProjectRead])
def list_projects(session: Session = Depends(get_session)):
    projects = session.exec(select(Project)).all()
    result = []
    for project in projects:
        places_count = len(project.places)
        is_completed = False
        if places_count > 0:
            is_completed = all(place.is_visited for place in project.places)

        result.append(ProjectRead(
            id=project.id,
            name=project.name,
            description=project.description,
            start_date=project.start_date,
            is_completed=is_completed,
            places_count=places_count
        ))
    return result


@app.get("/projects/{project_id}")
def get_project(project_id: int, session: Session = Depends(get_session)):
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    places_count = len(project.places)
    is_completed = False
    if places_count > 0:
        is_completed = all(place.is_visited for place in project.places)

    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "start_date": project.start_date,
        "is_completed": is_completed,
        "places_count": places_count,
        "places": [
            {
                "id": place.id,
                "external_id": place.external_id,
                "notes": place.notes,
                "is_visited": place.is_visited
            }
            for place in project.places
        ]
    }


@app.put("/projects/{project_id}", response_model=ProjectRead)
def update_project(project_id: int, project_update: ProjectUpdate, session: Session = Depends(get_session)):
    db_project = session.get(Project, project_id)
    if not db_project:
        raise HTTPException(status_code=404, detail="Project not found")

    project_data = project_update.model_dump(exclude_unset=True)
    for key, value in project_data.items():
        setattr(db_project, key, value)

    session.add(db_project)
    session.commit()
    session.refresh(db_project)

    places_count = len(db_project.places)
    is_completed = False
    if places_count > 0:
        is_completed = all(place.is_visited for place in db_project.places)

    return ProjectRead(
        id=db_project.id,
        name=db_project.name,
        description=db_project.description,
        start_date=db_project.start_date,
        is_completed=is_completed,
        places_count=places_count
    )


@app.delete("/projects/{project_id}")
def delete_project(project_id: int, session: Session = Depends(get_session)):
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    for place in project.places:
        if place.is_visited:
            raise HTTPException(
                status_code=400,
                detail="Cannot delete project with visited places"
            )

    session.delete(project)
    session.commit()
    return {"message": "Project deleted successfully"}


@app.post("/projects/{project_id}/places/", response_model=PlaceRead)
async def add_place_to_project(project_id: int, place: PlaceCreate, session: Session = Depends(get_session)):
    db_project = session.get(Project, project_id)
    if not db_project:
        raise HTTPException(status_code=404, detail="Project not found")

    if len(db_project.places) >= 10:
        raise HTTPException(
            status_code=400, detail="Project cannot have more than 10 places")

    exists = await validate_artwork_exists(place.external_id)
    if not exists:
        raise HTTPException(
            status_code=400, detail="Artwork does not exist in Art Institute API")

    for existing_place in db_project.places:
        if existing_place.external_id == place.external_id:
            raise HTTPException(
                status_code=400, detail="This place is already added to the project")

    db_place = Place(
        project_id=project_id,
        external_id=place.external_id,
        notes=place.notes,
        is_visited=False
    )
    session.add(db_place)
    session.commit()
    session.refresh(db_place)

    return PlaceRead(
        id=db_place.id,
        project_id=db_place.project_id,
        external_id=db_place.external_id,
        notes=db_place.notes,
        is_visited=db_place.is_visited
    )


@app.get("/projects/{project_id}/places/", response_model=List[PlaceRead])
def list_places(project_id: int, session: Session = Depends(get_session)):
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    return [
        PlaceRead(
            id=place.id,
            project_id=place.project_id,
            external_id=place.external_id,
            notes=place.notes,
            is_visited=place.is_visited
        )
        for place in project.places
    ]


@app.get("/places/{place_id}", response_model=PlaceRead)
def get_place(place_id: int, session: Session = Depends(get_session)):
    place = session.get(Place, place_id)
    if not place:
        raise HTTPException(status_code=404, detail="Place not found")

    return PlaceRead(
        id=place.id,
        project_id=place.project_id,
        external_id=place.external_id,
        notes=place.notes,
        is_visited=place.is_visited
    )


@app.put("/places/{place_id}", response_model=PlaceRead)
def update_place(place_id: int, place_update: PlaceUpdate, session: Session = Depends(get_session)):
    db_place = session.get(Place, place_id)
    if not db_place:
        raise HTTPException(status_code=404, detail="Place not found")

    place_data = place_update.model_dump(exclude_unset=True)
    for key, value in place_data.items():
        setattr(db_place, key, value)

    session.add(db_place)
    session.commit()
    session.refresh(db_place)

    return PlaceRead(
        id=db_place.id,
        project_id=db_place.project_id,
        external_id=db_place.external_id,
        notes=db_place.notes,
        is_visited=db_place.is_visited
    )
