from flask import Flask, render_template, redirect, url_for, request, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///kino.db'
app.secret_key = "supertajnyklic"
db = SQLAlchemy(app)

# --- DATABÁZE ---
class Sedacka(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cislo = db.Column(db.Integer)
    obsazeno = db.Column(db.Boolean, default=False)
    vlastnik = db.Column(db.String(100), nullable=True)
    film_id = db.Column(db.Integer, db.ForeignKey('film.id'), nullable=False)

class Uzivatel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    jmeno = db.Column(db.String(50), unique=True)
    heslo = db.Column(db.String(120))

film_zanr = db.Table('film_zanr',
    db.Column('film_id', db.Integer, db.ForeignKey('film.id'), primary_key=True),
    db.Column('zanr_id', db.Integer, db.ForeignKey('zanr.id'), primary_key=True)
)

class Film(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nazev = db.Column(db.String(100), nullable=False)
    delka = db.Column(db.Integer)
    zanry = db.relationship('Zanr', secondary=film_zanr, backref='filmy')
    sedacky = db.relationship('Sedacka', backref='film', lazy=True)

class Zanr(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nazev = db.Column(db.String(50), unique=True, nullable=False)

# --- VYTVOŘENÍ TABULEK A VÝCHOZÍCH DAT ---
with app.app_context():
    db.create_all()
    if not Film.query.first():
        z_scifi = Zanr(nazev="Sci-Fi")
        z_akcni = Zanr(nazev="Akční")
        z_komedie = Zanr(nazev="Komedie")

        f1 = Film(nazev="Duna: Část druhá", delka=166, zanry=[z_scifi, z_akcni])
        f2 = Film(nazev="Deadpool & Wolverine", delka=128, zanry=[z_akcni, z_komedie])
        f3 = Film(nazev="Pelíšky", delka=116, zanry=[z_komedie])

        db.session.add_all([z_scifi, z_akcni, z_komedie, f1, f2, f3])
        db.session.commit()

        for film in [f1, f2, f3]:
            for i in range(1, 51):
                db.session.add(Sedacka(cislo=i, obsazeno=False, film_id=film.id))
        db.session.commit()

# --- HLAVNÍ STRÁNKA ---
@app.route("/")
@app.route("/film/<int:film_id>")
def domovska_stranka(film_id=1):
    vybrany_film = Film.query.get_or_404(film_id)
    sedacky_z_db = Sedacka.query.filter_by(film_id=film_id).all()
    filmy_z_db = Film.query.all()
    pocet_obsazenych = Sedacka.query.filter_by(film_id=film_id, obsazeno=True).count()
    celkova_cena = pocet_obsazenych * 150

    return render_template(
        "index.html",
        sedacky=sedacky_z_db,
        filmy=filmy_z_db,
        vybrany_film=vybrany_film,
        celkova_cena=celkova_cena,
        prihlaseny_uzivatel=session.get("uzivatel")
    )

# --- REZERVACE ---
@app.route("/rezervace/<int:sedacka_id>")
def rezervace(sedacka_id):
    if "uzivatel" not in session:
        flash("Pro rezervaci sedačky se musíš nejprve přihlásit!", "error")
        return redirect(url_for("prihlaseni"))

    aktualni_uzivatel = session["uzivatel"]
    sedacka = Sedacka.query.get_or_404(sedacka_id)

    if sedacka.obsazeno:
        if sedacka.vlastnik == aktualni_uzivatel:
            sedacka.obsazeno = False
            sedacka.vlastnik = None
            flash(f"Tvoje rezervace sedačky {sedacka.cislo} byla zrušena.", "info")
        else:
            flash("Tuto sedačku si zarezervoval někdo jiný, nemůžeš ji zrušit!", "error")
    else:
        sedacka.obsazeno = True
        sedacka.vlastnik = aktualni_uzivatel
        flash(f"Úspěšně jsi zarezervoval sedačku {sedacka.cislo}!", "success")

    db.session.commit()
    return redirect(url_for('domovska_stranka', film_id=sedacka.film_id))

# --- REGISTRACE ---
@app.route("/registrace", methods=["GET", "POST"])
def registrace():
    if request.method == "POST":
        jmeno = request.form.get("jmeno")
        heslo = request.form.get("heslo")

        if Uzivatel.query.filter_by(jmeno=jmeno).first():
            flash("Tohle jméno už je zabrané! Zkus si vymyslet jiné.", "error")
            return redirect(url_for("registrace"))

        novy_uzivatel = Uzivatel(jmeno=jmeno, heslo=generate_password_hash(heslo))
        db.session.add(novy_uzivatel)
        db.session.commit()

        flash("Paráda, jsi zaregistrován! Nyní se můžeš přihlásit.", "success")
        return redirect(url_for("prihlaseni"))

    return render_template("registrace.html")

# --- PŘIHLÁŠENÍ ---
@app.route("/prihlaseni", methods=["GET", "POST"])
def prihlaseni():
    if request.method == "POST":
        jmeno = request.form.get("jmeno")
        heslo = request.form.get("heslo")

        uzivatel = Uzivatel.query.filter_by(jmeno=jmeno).first()
        if uzivatel and check_password_hash(uzivatel.heslo, heslo):
            session["uzivatel"] = uzivatel.jmeno
            flash(f"Vítej zpět, {uzivatel.jmeno}! Jsi úspěšně přihlášen.", "success")
            return redirect(url_for("domovska_stranka"))
        else:
            flash("Špatné jméno nebo heslo. Zkus to znovu.", "error")
            return redirect(url_for("prihlaseni"))

    return render_template("prihlaseni.html")

# --- ODHLÁŠENÍ ---
@app.route("/odhlaseni")
def odhlaseni():
    session.pop("uzivatel", None)
    flash("Byl jsi úspěšně odhlášen.", "info")
    return redirect(url_for("domovska_stranka"))

# --- TAJNÉ TLAČÍTKO PRO ADMINA ---
@app.route("/vycistit")
def vycistit_sal():
    if session.get("uzivatel") != "admin":
        flash("Na tuto akci nemáš práva!", "error")
        return redirect(url_for('domovska_stranka'))

    for sedacka in Sedacka.query.all():
        sedacka.obsazeno = False
        sedacka.vlastnik = None

    db.session.commit()
    flash("Admin vyčistil sál! Všechny rezervace byly smazány.", "success")
    return redirect(url_for('domovska_stranka'))

# --- O KINĚ ---
@app.route("/o-kine")
def o_kine():
    return render_template("o_kine.html")

if __name__ == "__main__":
    app.run(debug=True)